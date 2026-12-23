CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.api_responses (
    id              BIGSERIAL PRIMARY KEY,
    source          TEXT        NOT NULL,
    start_date      DATE        NOT NULL,
    end_date        DATE        NOT NULL,
    payload         JSONB       NOT NULL,
    fetched_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_date_range
        CHECK (start_date <= end_date),

    CONSTRAINT uq_raw_api_responses_source_dates
        UNIQUE (source, start_date, end_date)
);
