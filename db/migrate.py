"""Tiny migration runner for PostgreSQL."""

import sys
from pathlib import Path

import psycopg

from knowledgeops.config import get_settings


def run_migrations(db_url: str | None = None) -> list[str]:
    url = db_url or get_settings().database_url
    migrations_dir = Path(__file__).resolve().parent / "migrations"
    applied: list[str] = []

    with psycopg.connect(url, autocommit=False) as conn:
        with conn.cursor() as cur:
            # Create schema_migrations table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    filename    text PRIMARY KEY,
                    applied_at  timestamptz NOT NULL DEFAULT now()
                )
            """)

            # Fetch applied
            cur.execute("SELECT filename FROM schema_migrations")
            already_applied = {row[0] for row in cur.fetchall()}

            # Check if 0001 was already applied by docker-entrypoint
            cur.execute(
                "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'documents')"
            )
            tables_exist = bool(cur.fetchone()[0])

            sql_files = sorted(migrations_dir.glob("*.sql"))

            for sql_file in sql_files:
                filename = sql_file.name
                if filename in already_applied:
                    continue

                if filename == "0001_init.sql" and tables_exist:
                    # Docker entrypoint already ran 0001_init.sql
                    cur.execute(
                        "INSERT INTO schema_migrations (filename) VALUES (%s)",
                        (filename,),
                    )
                    conn.commit()
                    applied.append(filename)
                    print(f"Recorded pre-existing migration {filename}")
                    continue

                print(f"Applying migration {filename}...")
                content = sql_file.read_text(encoding="utf-8")
                cur.execute(content)
                cur.execute(
                    "INSERT INTO schema_migrations (filename) VALUES (%s)",
                    (filename,),
                )
                conn.commit()
                applied.append(filename)
                print(f"Applied migration {filename}")

    return applied


if __name__ == "__main__":
    url_arg = sys.argv[1] if len(sys.argv) > 1 else None
    newly_applied = run_migrations(url_arg)
    print(f"Migrations complete. {len(newly_applied)} applied.")
