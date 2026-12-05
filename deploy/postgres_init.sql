-- PostgreSQL schema for VoxAudit (policies, calls, violations, reviews, judge_results)

CREATE TABLE IF NOT EXISTS policies (
    id TEXT NOT NULL,
    version TEXT NOT NULL,
    yaml_body TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (id, version)
);

CREATE TABLE IF NOT EXISTS calls (
    call_id TEXT PRIMARY KEY,
    started_at TIMESTAMPTZ,
    ended_at TIMESTAMPTZ,
    agent_version TEXT,
    label_source TEXT DEFAULT 'runtime'
);

CREATE TABLE IF NOT EXISTS violations (
    id BIGSERIAL PRIMARY KEY,
    call_id TEXT NOT NULL,
    invariant_id TEXT NOT NULL,
    invariant_version TEXT NOT NULL,
    severity TEXT NOT NULL,
    tier INT NOT NULL,
    witness JSONB NOT NULL,
    detected_at TIMESTAMPTZ DEFAULT NOW(),
    review_status TEXT DEFAULT 'unreviewed',
    UNIQUE (call_id, invariant_id)
);

CREATE TABLE IF NOT EXISTS reviews (
    id BIGSERIAL PRIMARY KEY,
    violation_id BIGINT NOT NULL REFERENCES violations(id),
    reviewer TEXT NOT NULL,
    label TEXT NOT NULL,
    note TEXT,
    ts TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS judge_results (
    id BIGSERIAL PRIMARY KEY,
    call_id TEXT NOT NULL,
    model TEXT NOT NULL,
    verdict JSONB NOT NULL,
    ts TIMESTAMPTZ DEFAULT NOW()
);
