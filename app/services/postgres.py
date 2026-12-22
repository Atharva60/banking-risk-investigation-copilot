"""Construct a PostgreSQL DSN without printing secrets."""
from app.config import setting


def database_url(admin=False):
    key = "DATABASE_ADMIN_URL" if admin else "DATABASE_URL"
    value = setting(key)
    if value:
        return value
    if setting("ENVIRONMENT", "local") == "local":
        if admin:
            raise ValueError("DATABASE_ADMIN_URL is required for schema changes.")
        return "postgresql://risk_reader:local-reader-only@localhost:55432/risk"
    import psycopg.conninfo
    return psycopg.conninfo.make_conninfo(
        host=setting("DB_HOST", "localhost"), port=setting("DB_PORT", "5432"),
        dbname=setting("DB_NAME", "risk"), user=setting("DB_USER", "risk_reader"),
        password=setting("DB_PASSWORD", ""), sslmode=setting("DB_SSLMODE", "verify-full"),
        sslrootcert=setting("DB_SSLROOTCERT", "/app/certs/rds.pem"),
    )
