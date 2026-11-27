"""Durable PostgreSQL-backed solver worker loop scaffold (PRD §11).

Run in a separate bounded process:
    python -m app.worker.runner

Responsibilities:
- Claim `QUEUED` (or lease-expired `RUNNING`) jobs from `solver_runs` using
  `FOR UPDATE SKIP LOCKED`.
- Decrypt frozen `schedule_instances.encrypted_payload` via AES-256-GCM into an
  immutable `InstanceDTO`.
- Dispatch to Joint CP-SAT / ALNS / Minimal-Change Repair / Baselines / Diagnostics.
- Independently validate every candidate via `IndependentScheduleValidator`.
- Persist encrypted `schedule_versions`, `schedule_events`, and `run_metrics`
  without ever mutating published schedules.
"""

from __future__ import annotations

import logging
import socket
import time

from app.core.config import get_settings
from app.core.logging import configure_logging

logger = logging.getLogger("schedweave.worker")


def run_worker_loop(*, max_cycles: int | None = None) -> None:
    settings = get_settings()
    configure_logging(debug=settings.app_debug)
    worker_id = f"{socket.gethostname()}-worker"
    logger.info(
        "SchedWeave solver worker scaffold started (worker_id=%s, poll=%.1fs, lease=%ds)",
        worker_id,
        settings.worker_poll_interval_seconds,
        settings.worker_lease_seconds,
    )

    cycles = 0
    while max_cycles is None or cycles < max_cycles:
        # Phase 2: poll `solver_runs` with `FOR UPDATE SKIP LOCKED`, renew leases,
        # execute solver engines, independently validate, and persist encrypted outputs.
        cycles += 1
        if max_cycles is not None and cycles >= max_cycles:
            break
        time.sleep(settings.worker_poll_interval_seconds)


if __name__ == "__main__":
    run_worker_loop()
