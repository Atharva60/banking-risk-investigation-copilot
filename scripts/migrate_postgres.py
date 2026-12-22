"""Idempotent local/RDS schema migration and synthetic seed. Requires owner DSN."""
import json
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
from app.config import ROOT, setting
from app.services.postgres import database_url


def main():
    with psycopg.connect(database_url(admin=True), connect_timeout=10) as connection:
        connection.execute((ROOT / "infrastructure/sql/001_evidence.sql").read_text())
        for row in json.loads((ROOT / "data/scenarios.json").read_text()):
            connection.execute("""INSERT INTO case_evidence VALUES (%s,%s,%s,%s,%s,%s)
                ON CONFLICT (merchant_id,case_id) DO UPDATE SET
                transaction_data=excluded.transaction_data,order_data=excluded.order_data,
                refund_data=excluded.refund_data,communications=excluded.communications""",
                (row["merchant_id"], row["case_id"], Jsonb(row["transaction"]), Jsonb(row["order"]),
                 Jsonb(row["refund"]), Jsonb(row["communications"])))
        if not connection.execute("SELECT 1 FROM pg_roles WHERE rolname='risk_reader'").fetchone():
            password = setting("PG_READER_PASSWORD")
            if not password:
                raise ValueError("PG_READER_PASSWORD is required when creating the reader role.")
            connection.execute(sql.SQL("CREATE ROLE risk_reader LOGIN PASSWORD {}").format(sql.Literal(password)))
        connection.execute("GRANT USAGE ON SCHEMA public TO risk_reader")
        connection.execute("GRANT SELECT ON case_evidence TO risk_reader")
        connection.execute("ALTER ROLE risk_reader SET default_transaction_read_only = on")
    print("Migration 001 applied; synthetic evidence seeded; runtime reader has SELECT only.")


if __name__ == "__main__":
    main()
