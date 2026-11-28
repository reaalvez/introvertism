import asyncio
import atexit
from collections import deque
from collections.abc import AsyncGenerator, Generator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import logging
import queue
import threading
import time
from typing import Any

from fastapi import Request
import psycopg
from psycopg.pq import TransactionStatus
from psycopg.rows import dict_row
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings, get_settings

logger = logging.getLogger("schedweave.db")

_ConnItem = tuple[psycopg.Connection[dict[str, Any]], float]


def open_connection(settings: Settings | None = None) -> psycopg.Connection[dict[str, Any]]:
    """Open a raw psycopg 3 connection configured with dict rows."""
    cfg = settings or get_settings()
    return psycopg.connect(
        cfg.database_url,
        connect_timeout=cfg.db_connect_timeout_seconds,
        row_factory=dict_row,
    )


def _resolve_waiter(fut: asyncio.Future[_ConnItem], item: _ConnItem) -> bool:
    if fut.done():
        return False
    fut.set_result(item)
    return True


class ConnectionPool:
    """Thread-safe LIFO connection pool for psycopg 3 with FIFO async waiters."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._min_size = max(0, settings.db_pool_min_size)
        self._max_size = max(1, settings.db_pool_max_size, self._min_size)
        self._timeout = max(0.5, settings.db_pool_timeout_seconds)
        self._max_lifetime = max(30.0, settings.db_pool_max_lifetime_seconds)
        self._idle: queue.LifoQueue[_ConnItem] = queue.LifoQueue()
        self._waiters: deque[tuple[asyncio.AbstractEventLoop, asyncio.Future[_ConnItem]]] = deque()
        self._lock = threading.Lock()
        self._created = 0
        self._closed = False

    @property
    def timeout(self) -> float:
        return self._timeout

    @property
    def max_size(self) -> int:
        return self._max_size

    def _new_conn(self) -> _ConnItem:
        conn = open_connection(self._settings)
        conn.prepare_threshold = 1
        return conn, time.monotonic()

    def _discard(self, conn: psycopg.Connection[dict[str, Any]]) -> None:
        try:
            conn.close()
        except Exception:
            pass
        with self._lock:
            self._created = max(0, self._created - 1)

    def create_reserved_conn(self) -> _ConnItem:
        """Open a connection for a slot already reserved in `_created`."""
        try:
            return self._new_conn()
        except Exception:
            with self._lock:
                self._created = max(0, self._created - 1)
            raise

    def warm_up(self) -> None:
        """Pre-open `min_size` idle connections in parallel so initial bursts avoid cold connects."""
        with self._lock:
            if self._closed:
                return
            needed = max(0, self._min_size - self._created)
            self._created += needed

        if needed <= 0:
            return

        def _open_one(_: int) -> None:
            try:
                item = self._new_conn()
                self._idle.put(item)
            except Exception:
                with self._lock:
                    self._created = max(0, self._created - 1)
                logger.warning("Failed to pre-warm DB connection", exc_info=True)

        workers = min(needed, 16)
        with ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(_open_one, range(needed)))

    def _pop_valid_idle_locked(self, now: float) -> _ConnItem | None:
        while True:
            try:
                conn, created_at = self._idle.get_nowait()
            except queue.Empty:
                return None
            if conn.closed or conn.broken or (now - created_at) > self._max_lifetime:
                try:
                    conn.close()
                except Exception:
                    pass
                self._created = max(0, self._created - 1)
                continue
            return conn, created_at

    def acquire(self) -> _ConnItem:
        deadline = time.monotonic() + self._timeout
        while True:
            with self._lock:
                if self._closed:
                    raise RuntimeError("Database connection pool is closed.")
                item = self._pop_valid_idle_locked(time.monotonic())
                if item is not None:
                    return item
                create_new = False
                if self._created < self._max_size:
                    self._created += 1
                    create_new = True

            if create_new:
                return self.create_reserved_conn()

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(
                    f"Timed out waiting for a PostgreSQL connection from pool (max_size={self._max_size})."
                )
            try:
                conn, created_at = self._idle.get(timeout=remaining)
            except queue.Empty as exc:
                raise TimeoutError(
                    f"Timed out waiting for a PostgreSQL connection from pool (max_size={self._max_size})."
                ) from exc

            if conn.closed or conn.broken or (time.monotonic() - created_at) > self._max_lifetime:
                self._discard(conn)
                continue
            return conn, created_at

    async def acquire_async(self) -> _ConnItem:
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[_ConnItem] | None = None
        create_new = False

        with self._lock:
            if self._closed:
                raise RuntimeError("Database connection pool is closed.")
            item = self._pop_valid_idle_locked(time.monotonic())
            if item is not None:
                return item
            if self._created < self._max_size:
                self._created += 1
                create_new = True
            else:
                fut = loop.create_future()
                self._waiters.append((loop, fut))

        if create_new:
            return await run_in_threadpool(self.create_reserved_conn)

        assert fut is not None
        try:
            return await asyncio.wait_for(asyncio.shield(fut), timeout=self._timeout)
        except BaseException:
            if fut.done() and not fut.cancelled():
                # Connection was handed off concurrently right as timeout/cancel occurred.
                handed = fut.result()
                self.release(*handed)
            else:
                fut.cancel()
            raise

    def release(self, conn: psycopg.Connection[dict[str, Any]], created_at: float) -> None:
        with self._lock:
            closed = self._closed
        if closed or conn.closed or conn.broken:
            self._discard(conn)
            return

        try:
            tx_status = conn.info.transaction_status
            if tx_status != TransactionStatus.IDLE:
                conn.rollback()
            if conn.autocommit:
                conn.autocommit = False
        except Exception:
            self._discard(conn)
            return

        item = (conn, created_at)
        while True:
            with self._lock:
                if self._closed:
                    break
                if not self._waiters:
                    self._idle.put(item)
                    return
                waiter_loop, waiter_fut = self._waiters.popleft()

            if waiter_fut.done():
                continue
            try:
                waiter_loop.call_soon_threadsafe(self._deliver_or_requeue, waiter_fut, item)
                return
            except RuntimeError:
                # Waiter's event loop has already closed; try next waiter.
                continue

        self._discard(conn)

    def _deliver_or_requeue(self, waiter_fut: asyncio.Future[_ConnItem], item: _ConnItem) -> None:
        if not _resolve_waiter(waiter_fut, item):
            self.release(*item)

    def close(self) -> None:
        with self._lock:
            self._closed = True
            waiters = list(self._waiters)
            self._waiters.clear()
        for waiter_loop, waiter_fut in waiters:
            if not waiter_fut.done():
                try:
                    waiter_loop.call_soon_threadsafe(waiter_fut.cancel)
                except RuntimeError:
                    pass
        while True:
            try:
                conn, _ = self._idle.get_nowait()
                self._discard(conn)
            except queue.Empty:
                break


_POOLS_LOCK = threading.Lock()
_POOLS: dict[tuple[str, int, int, int], ConnectionPool] = {}


def get_pool(settings: Settings | None = None) -> ConnectionPool:
    cfg = settings or get_settings()
    key = (
        cfg.database_url,
        cfg.db_connect_timeout_seconds,
        cfg.db_pool_min_size,
        cfg.db_pool_max_size,
    )
    with _POOLS_LOCK:
        pool = _POOLS.get(key)
        if pool is None:
            pool = ConnectionPool(cfg)
            _POOLS[key] = pool
        return pool


def close_all_pools() -> None:
    with _POOLS_LOCK:
        pools = list(_POOLS.values())
        _POOLS.clear()
    for pool in pools:
        pool.close()


atexit.register(close_all_pools)


@contextmanager
def db_session(
    settings: Settings | None = None,
    *,
    autocommit: bool = False,
) -> Generator[psycopg.Connection[dict[str, Any]], None, None]:
    """Context manager yielding a pooled PostgreSQL connection."""
    pool = get_pool(settings)
    conn, created_at = pool.acquire()
    try:
        if conn.autocommit != autocommit:
            conn.autocommit = autocommit
        yield conn
        if not autocommit and conn.info.transaction_status == TransactionStatus.INTRANS:
            conn.commit()
    except Exception:
        if not autocommit and conn.info.transaction_status != TransactionStatus.IDLE:
            try:
                conn.rollback()
            except Exception:
                pass
        raise
    finally:
        pool.release(conn, created_at)


async def get_db(
    request: Request,
) -> AsyncGenerator[psycopg.Connection[dict[str, Any]], None]:
    """FastAPI dependency providing a pooled PostgreSQL connection with FIFO async waiting.

    Read-only HTTP methods (GET/HEAD/OPTIONS) use `autocommit=True` to skip
    per-request `BEGIN` / `COMMIT` round-trips while keeping single-statement safety.
    """
    is_read_only = request.method in ("GET", "HEAD", "OPTIONS")
    pool = get_pool()
    conn, created_at = await pool.acquire_async()
    try:
        if conn.autocommit != is_read_only:
            conn.autocommit = is_read_only
        yield conn
        if not is_read_only and conn.info.transaction_status == TransactionStatus.INTRANS:
            await run_in_threadpool(conn.commit)
    except Exception:
        if not is_read_only and conn.info.transaction_status != TransactionStatus.IDLE:
            try:
                await run_in_threadpool(conn.rollback)
            except Exception:
                pass
        raise
    finally:
        if conn.info.transaction_status != TransactionStatus.IDLE:
            await run_in_threadpool(pool.release, conn, created_at)
        else:
            pool.release(conn, created_at)


def check_database_health(settings: Settings | None = None) -> dict[str, Any]:
    """Verify PostgreSQL connectivity and return basic server metadata."""
    try:
        with db_session(settings, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT current_database() AS database, version() AS server_version;")
                row = cur.fetchone() or {}
        return {
            "status": "ok",
            "database": row.get("database"),
            "server_version": row.get("server_version"),
        }
    except Exception as exc:  # pragma: no cover - depends on local DB state
        return {
            "status": "error",
            "detail": str(exc),
        }
