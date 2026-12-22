CREATE TABLE IF NOT EXISTS schema_migrations (version text PRIMARY KEY);
CREATE TABLE IF NOT EXISTS case_evidence (
    merchant_id text NOT NULL, case_id text NOT NULL,
    transaction_data jsonb NOT NULL, order_data jsonb NOT NULL,
    refund_data jsonb NOT NULL, communications jsonb NOT NULL,
    PRIMARY KEY (merchant_id, case_id)
);
CREATE INDEX IF NOT EXISTS case_evidence_case_idx ON case_evidence(case_id);
INSERT INTO schema_migrations(version) VALUES ('001') ON CONFLICT DO NOTHING;
