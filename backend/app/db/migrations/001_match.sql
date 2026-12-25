CREATE TABLE IF NOT EXISTS users (
 id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
 password TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','fan')));
CREATE TABLE IF NOT EXISTS sessions (
 digest TEXT PRIMARY KEY, "user" TEXT NOT NULL REFERENCES users, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS matches (
 id TEXT PRIMARY KEY, state TEXT NOT NULL, due DOUBLE PRECISION NOT NULL);
CREATE TABLE IF NOT EXISTS balls (
 seq INTEGER PRIMARY KEY, game INTEGER NOT NULL, innings INTEGER NOT NULL,
 data TEXT NOT NULL, commentary TEXT, source TEXT, lease DOUBLE PRECISION DEFAULT 0);
CREATE INDEX IF NOT EXISTS by_innings ON balls(game, innings, seq);
CREATE INDEX IF NOT EXISTS pending ON balls(seq) WHERE commentary IS NULL;
CREATE TABLE IF NOT EXISTS predictions (
 "user" TEXT REFERENCES users, game INTEGER, innings INTEGER, over_no INTEGER,
 bucket TEXT NOT NULL, points INTEGER, PRIMARY KEY(game,innings,over_no,"user"));
CREATE INDEX IF NOT EXISTS mine ON predictions("user",game,innings,over_no);
CREATE TABLE IF NOT EXISTS chat (
 id INTEGER PRIMARY KEY, "user" TEXT REFERENCES users, text TEXT, sent DOUBLE PRECISION);
CREATE TABLE IF NOT EXISTS attempts (scope TEXT, at DOUBLE PRECISION);
CREATE INDEX IF NOT EXISTS throttle ON attempts(scope,at);
CREATE INDEX IF NOT EXISTS expired ON attempts(at);
CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS summaries (
 game INTEGER, innings INTEGER, seq INTEGER, payload TEXT, PRIMARY KEY(game,innings));
CREATE TABLE IF NOT EXISTS alerts (
 seq INTEGER PRIMARY KEY, payload TEXT, expires DOUBLE PRECISION);
CREATE TABLE IF NOT EXISTS subscriptions (
 endpoint TEXT PRIMARY KEY, "user" TEXT REFERENCES users, data TEXT, expires DOUBLE PRECISION);
CREATE INDEX IF NOT EXISTS ranks ON predictions("user",points) WHERE points IS NOT NULL;

