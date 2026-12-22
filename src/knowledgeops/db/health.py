"""Database reachability check. The app starts even when the database is down."""

import psycopg


def database_ok(url: str) -> bool:
    try:
        with psycopg.connect(url, connect_timeout=2) as conn:
            row = conn.execute(
                "SELECT extname FROM pg_extension WHERE extname = 'vector'"
            ).fetchone()
            return row is not None
    except psycopg.Error:
        return False
