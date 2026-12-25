CREATE TABLE IF NOT EXISTS ai_batches (
 id TEXT PRIMARY KEY,
 first_seq INTEGER NOT NULL,
 lease DOUBLE PRECISION NOT NULL DEFAULT 0,
 completed INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS planned_deliveries (
 seq INTEGER PRIMARY KEY,
 batch_id TEXT NOT NULL REFERENCES ai_batches(id),
 data TEXT NOT NULL,
 line TEXT,
 source TEXT,
 recap_candidates TEXT,
 recap TEXT);
CREATE INDEX IF NOT EXISTS planned_by_batch ON planned_deliveries(batch_id, seq);
CREATE TABLE IF NOT EXISTS ai_requests (
 kind TEXT NOT NULL,
 at DOUBLE PRECISION NOT NULL);
CREATE INDEX IF NOT EXISTS ai_request_time ON ai_requests(at);
CREATE TABLE IF NOT EXISTS ai_cooldown (
 id INTEGER PRIMARY KEY,
 until_at DOUBLE PRECISION NOT NULL);
