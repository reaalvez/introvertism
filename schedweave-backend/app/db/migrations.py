from pathlib import Path

from app.core.config import Settings
from app.db.connection import db_session

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def list_migration_files() -> list[Path]:
    """Return ordered SQL migration files in `app/db/migrations`."""
    if not MIGRATIONS_DIR.exists():
        return []
    return sorted(MIGRATIONS_DIR.glob("*.sql"))


def apply_migrations(settings: Settings | None = None) -> list[str]:
    """Apply pending SQL migrations tracked in `schema_migrations`."""
    applied_now: list[str] = []
    with db_session(settings) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """
            )
            cur.execute("SELECT version FROM schema_migrations;")
            existing = {row["version"] for row in cur.fetchall()}

            for path in list_migration_files():
                if path.name in existing:
                    continue
                sql = path.read_text(encoding="utf-8")
                cur.execute(sql)
                cur.execute(
                    "INSERT INTO schema_migrations (version) VALUES (%s);",
                    (path.name,),
                )
                applied_now.append(path.name)
    return applied_now
