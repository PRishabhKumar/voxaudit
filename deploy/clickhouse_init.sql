-- ClickHouse analytics schema for VoxAudit (4M+ events/day, partitioned by day)

CREATE TABLE IF NOT EXISTS events (
    call_id String,
    seq UInt32,
    ts DateTime64(3, 'UTC'),
    type LowCardinality(String),
    speaker LowCardinality(Nullable(String)),
    text_masked Nullable(String),
    tool_name LowCardinality(Nullable(String))
)
ENGINE = MergeTree()
PARTITION BY toYYYYMMDD(ts)
ORDER BY (call_id, seq)
TTL toDateTime(ts) + INTERVAL 30 DAY;

CREATE TABLE IF NOT EXISTS verdicts (
    call_id String,
    invariant_id LowCardinality(String),
    invariant_version String,
    verdict LowCardinality(String),
    severity LowCardinality(String),
    tier UInt8,
    detected_at DateTime64(3, 'UTC')
)
ENGINE = MergeTree()
PARTITION BY toYYYYMMDD(detected_at)
ORDER BY (invariant_id, detected_at, call_id)
TTL toDateTime(detected_at) + INTERVAL 90 DAY;
