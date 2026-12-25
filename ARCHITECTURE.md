# Krikbuzz Live architecture

## Runtime

The browser uses one origin for the React app, REST and WebSocket. FastAPI serves the Vite build. During development Vite proxies API requests and WebSocket upgrades. An optional local Compose profile adds Caddy in front of two FastAPI instances sharing PostgreSQL and Redis. It is separate from the actual hosted deployment described below.

A single match, `demo`, loops through games. Its sequence number increases across innings and game boundaries. SQLite uses WAL and immediate write transactions locally. PostgreSQL uses pooled connections, repeatable-read snapshots and a transaction-scoped advisory lock for writes to this match. Both stores use the same ordered migrations. Provider calls and network sends run outside write transactions.

### Current public deployment — Northflank

```mermaid
flowchart TD
    Fan["React web client / PWA"] <-->|"HTTPS + WebSocket (WSS)"| Edge["Northflank HTTPS ingress · London"]
    Edge <--> API["FastAPI REST API + built React UI"]
    subgraph Service["Single 0.2 vCPU / 512 MB container"]
        API
        Sim["Simulator · 2.4-second cadence"]
        Hub["In-process WebSocket hub"]
        AI["Async commentary, Q&A and moderation"]
    end
    API --- Hub
    API --- AI
    Sim -->|"Committed balls and events"| DB[("Private PostgreSQL 17 · 6 GB")]
    API <-->|"State and transactions over private TLS"| DB
    DB -->|"Durable event reader"| Hub
    Hub -->|"Fan-out through WebSocket"| API
    AI <-->|"Validated model requests"| LLM["Google Gemini"]
    AI <-->|"Recorded facts, jobs and results"| DB
```

The submitted deployment uses one Northflank service and one persistent managed database in the same region. The public ingress serves both HTTP and WebSocket on one origin; the database remains private. Redis is not configured on this deployment. Persistent database storage preserves recorded play and accounts when the application container restarts, but a single database replica is not high availability.

### Optional scaled architecture — Docker Compose with Redis

```mermaid
flowchart TD
    Fan["React web client / PWA"] <-->|"REST + WebSocket"| Edge["Caddy HTTPS proxy (optional Compose setup)"]
    Edge <--> A["FastAPI instance A"]
    Edge <--> B["FastAPI instance B"]
    A <-->|"State, events and transactions"| DB[("PostgreSQL")]
    B <-->|"State, events and transactions"| DB
    A <-->|"Event wakeups"| Redis[("Redis pub/sub")]
    B <-->|"Event wakeups"| Redis
    A <-->|"Validated model requests"| LLM["Gemini / configured LLM"]
    B <-->|"Validated model requests"| LLM
    A --- Tick["Simulator and AI jobs; shared locks and leases"]
    B --- Tick
    Tick --- DB
```

Locally, the browser connects directly to one FastAPI instance using SQLite in place of PostgreSQL. Caddy and Redis are optional in that setup. The database, not Redis, is the authoritative source of delivery order. The two-instance diagram represents a supported deployment topology, not the live competition configuration.

## Data model

The SQL schema and migrations live in `backend/app/db/migrations/`. The following table describes the persisted keys and responsibilities.

| Table | Key / relationship | Purpose |
| --- | --- | --- |
| `users` | ID; unique email | Account, salted password hash, role |
| `sessions` | Token digest; references user | Expiring bearer authentication |
| `matches` | Match ID | Current snapshot and next simulation due time |
| `balls` | Global sequence; indexed by game and innings | Delivery record, commentary, source and processing lease |
| `predictions` | Game, innings, over, user; references user | Unique prediction, bucket and nullable settled points |
| `chat` | Message ID; references user | Moderated text and send timestamp |
| `events` | Increasing event ID | Durable recent stream of balls, commentary, chat, rankings and summaries |
| `summaries` | Game and innings | Completed innings recap, final ball sequence and processing lease |
| `attempts` | Scope and timestamp indexed | Shared rate-limit accounting |
| `ai_batches`, `planned_deliveries` | Batch ID and global delivery sequence | Private simulation plan, lease and validated commentary selections |
| `ai_requests`, `ai_cooldown`, `ai_protocol` | Request timestamps and singleton metadata | Shared provider budget, cooldown and batch protocol revision |
| `subscriptions`, `alerts` | Push endpoint and wicket sequence | Opt-in notification registration and work queue |

`game` distinguishes successive simulated matches with the same public ID, `demo`. All public predictions refer to a specific game, and `balls.seq` remains increasing across games.

## Contract

| Method | Route | Behaviour |
| --- | --- | --- |
| GET | /api/health | Returns `{"status":"ok"}` after a database read |
| GET | /api/ready | Checks simulator freshness and indicates model configuration and last commentary source |
| GET | /api/clock | Returns server epoch time in integer milliseconds for latency-test calibration |
| POST | /api/auth/signup | email, password, name. Password: 8–128 characters, uppercase, lowercase, digit and special character. Returns token and fan user |
| POST | /api/auth/login | email, password. Returns token and user |
| POST | /api/auth/logout | Revokes the submitted bearer token |
| GET | /api/matches | Object with matches array. Read the nextPrediction object for the open window |
| GET | /api/matches/demo/state | Snapshot with recent balls, users' public chat, leaderboard, highlights and optional personal picks |
| GET | /api/matches/demo/balls?since=10 | JSON object containing all strictly newer balls through a fixed high-water mark, ascending |
| WS | /ws?matchId=demo&since=10 | Public JSON ball, commentary, chat, leaderboard and summary events |
| POST | /api/matches/demo/predictions | Fan bearer token and innings, over, bucket. Optional game guards against stale submissions |
| GET | /api/matches/demo/predictions | Last ten personal picks with points |
| GET | /api/matches/demo/leaderboard | Top 100 by total, exact hits, name and ID |
| POST | /api/matches/demo/chat | Bearer token and text. Abuse 422, excess 429, moderation unavailable 503 |
| POST | /api/matches/demo/ask | question. Returns answer, source and the sequence used |
| POST | /api/matches/demo/simulate | Admin only. Appends one outcome. Default is a single |

Use `Authorization: Bearer <token>` for protected operations. Signup always creates a fan. The three prediction buckets are `0-5`, `6-10` and `11+`.

## Delivery and reconnect

1. Every instance checks the persisted due time under the write lock. Only one can advance a due tick. The scoring engine applies the next outcome to a copy of the match state.
2. The same transaction commits the sequenced ball, snapshot, settled predictions and event records. A rollback leaves the previous score intact.
3. Each worker reads events in commit order. Local notifications and Redis wake the reader. A periodic database read every 180 ms recovers missed signals. The event table retains a recent window. The full ball log remains available for replay.
4. A connecting socket registers a bounded mailbox before capturing the event ID and latest sequence in one snapshot. The server streams balls after the requested cursor through that sequence in ascending pages. It drains the mailbox afterward, discarding events already covered by the snapshot.
5. Each socket has its own sender. A gap or queue overflow closes the connection so the client can resume from its last consecutive sequence. The client refreshes the scorecard, chat, predictions and delayed commentary from a snapshot.

The REST history endpoint also captures an upper sequence before streaming results. Send the latest known cursor to avoid reading the entire match history.

### Delivery latency measurement

The public release checker measures 50 WebSocket connections receiving the same 10 deliveries (500 messages total). It checks contiguous sequences and compares server timestamps with client monotonic receive times. Calls to `/api/clock` before and after the run establish a clock-offset interval; the test does not assume that the laptop wall clock is synchronized. It fails if the conservative maximum cannot be established below 1,000 ms. The reconnect phase separately checks missed deliveries followed by a live ball.

On 26 December 2026, the public check reported a 436 ms conservative maximum latency, a 2,403 ms longest simulator interval, and 12 replayed balls followed by a live ball. See [README.md](README.md#public-release-test-26-december-2026) for the full measurements.

## Cricket and predictions

The simulator covers two 20-over innings with six legal balls per over. Strike changes on odd runs and at over end. Wides and no-balls each add one extra and consume a sequence number without advancing the legal count. A wicket is a zero-run legal bowler dismissal. Combined extras, free hits, byes, run-outs, super overs and weather are outside this simplified model. Run rate equals six times runs divided by legal balls, with a zero guard. Displayed overs use quotient and remainder. A feed label such as 4.6 corresponds to 5.0 completed overs.

Bowling figures and partnerships count runs on extras and balls only on legal deliveries. Wickets reset the current partnership. The UI omits unavailable historical figures.

Each cycle increments game, resets innings to 1 and preserves sequence. The first side can bat for 120 legal balls or ten dismissals. The second can also finish by passing the first side's total. Over numbers are one-based. Before the first attempted delivery the upcoming over is open, including at exactly six legal balls. A wide or no-ball starts the over for locking. Once it starts, fans can predict the following over. A wicket ending the innings early can leave a future pick unplayed, worth no points. The final over in progress is scored on the actual runs made, even if shortened.

The prediction transaction checks the current match under the same write lock and inserts one row per game, innings, over and user. The primary key rejects duplicates. Settlement updates only rows whose points are null. Adjacent buckets in either direction earn three, an exact bucket earns ten and a two-step miss earns zero. Extras count. Rankings accumulate across demo cycles.

## Accounts and fan safety

Passwords use salted scrypt. The database stores a SHA-256 digest of each random session token. Tokens expire in 24 hours and the browser holds its token in session storage. Roles come from the server on every protected request. Promotion uses a server-side CLI and revokes prior sessions. Chat attempts count against a database-backed rolling window of five per user per ten seconds, including rejected attempts. Moderation precedes persistence. The UI escapes user-provided text. Keep the site on HTTPS and use a separate origin for untrusted apps.

## AI boundaries

### Commentary and innings summaries

The simulator can run ahead privately because it owns the delivery stream. A worker applies the scoring engine to a copy of committed state and records a private batch of planned deliveries. Predictions, public snapshots, WebSocket replay and match answers read only committed play. An admin override invalidates the remaining plan. Workers recheck leases before applying results.

Each delivery produces three candidate lines derived from that ball's fields. The model selects a letter for each keyed delivery. Keys stay fixed across a targeted retry, so a missing entry cannot shift selections to other balls. Recaps use three distinct indices from candidates scoped to the completed innings. The server validates all selections.

The simulator publishes one ball every 2.4 seconds regardless of provider latency. If a selection is pending, the ball carries a deterministic line marked `rules`. A valid late response updates the original sequence. A recap is released only when the innings ends. This design limits phrasing variety. An external live feed would require inference after each observed delivery.

### Match questions

The model can propose a structured query. The server validates its table, fields, filters, operation and explicit metric against supported match data. It computes the result and formats the response locally. The model cannot execute SQL or supply display numbers. A valid query can still misinterpret intent, so tests cover similar metrics such as total runs and strike rate.

A missing player is distinct from a roster member who has yet to bat. Unknown players, unsupported statistics and future outcomes receive a scoped response. Greetings and model identity questions use controlled replies. Only a validated public model ID may be displayed.

### Moderation and quota

A local filter rejects clear abuse. With a configured provider, remaining messages require an explicit safe verdict. Abuse returns HTTP 422. Unavailable or ambiguous moderation returns 503 without persisting the text. Development without a provider uses only the local filter.

Batch mode reserves requests in the shared database, including failed attempts. The default rolling limits are 480 requests per day, 330 for batches and 12 per minute. One minute slot is reserved for batch work. HTTP 429 triggers a shared cooldown. Provider checks and other applications can consume quota outside these counters.

## Browser state

The client matches late commentary to its delivery sequence. Pausing commentary freezes the visible feed while the score and reconnect cursor continue advancing. The live view reserves space for the scoreboard, over strip and commentary viewport. The analysis tab draws shot directions from the simulator's stored fields.

Broadcast audio starts on user interaction and skips replayed events. [Audio sources](docs/AUDIO.md) documents the local clips. The service worker versions the app shell and static assets. The browser saves the latest public scorecard with a timestamp for offline use. Tokens and private API responses stay outside the offline cache.

## Deployment trade-offs

| Decision | Benefit | Limitation |
| --- | --- | --- |
| Single public API instance | Simple, low-cost deployment with no cross-instance fan-out dependency | Service restarts disconnect clients; no application high availability |
| Private PostgreSQL | Durable state and transactional prediction locking | Single database replica and finite storage; no configured backup schedule in the submitted setup |
| Durable event log with optional Redis wakeups | Reconnect correctness does not depend on ephemeral pub/sub | Database polling and replay queries still consume capacity |
| Same-origin UI and API | Simple HTTPS/WSS routing and no extra browser CORS configuration | UI and API releases share a deployment lifecycle |
| Constrained, batched AI selection | Reduces inference requests; server-owned facts prevent invented displayed statistics | Provider quota or failures can cause explicitly labeled rules-based fallbacks; phrasing variety is limited |

The free hosting and model budgets are constraints, not uptime guarantees. Monitor memory, CPU, database growth, request budget, and commentary coverage throughout the evaluation period.

## Scaling limits

At 100,000 viewers, a 3 KB event every 2.4 seconds needs roughly 125 MB/s of outbound application data before protocol overhead. Connection memory, file descriptors and event-loop delays also need measurement. The local and public 50-client checks cannot establish this capacity. Outbound bandwidth, connection memory, and event-loop scheduling are likely first bottlenecks on the current single instance; measurement at larger concurrency would be needed to identify the actual first limit.

Partition socket workers and write locks by match, send compact deltas and reserve separate capacity for replay bursts. Chat writes and inference limits need independent monitoring. Track sequence gaps, tail latency, queue depth, moderation failures and commentary fallback rates. The two-instance Compose deployment still shares one host.
