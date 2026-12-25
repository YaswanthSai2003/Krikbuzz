# Krikbuzz Live

A mobile-first match centre for a simulated India–Australia T20. The `demo` match runs continuously. Fans can follow every ball, inspect the scorecard, predict the next over, chat and ask questions about recorded play.

The React client and FastAPI server are separate projects served from one origin. FastAPI serves the built UI, REST endpoints and WebSocket on port 8000. Development uses SQLite by default. The included Compose stack runs two app instances with PostgreSQL and Redis.

## Start on Windows

Use Python 3.11 or 3.12. A fresh Git checkout also needs Node.js 22.14 or newer and npm to build the client. Open the project root in VS Code and run this in PowerShell.

```powershell
.\start.cmd
```

Open [the match centre](http://127.0.0.1:8000) after startup. The launcher creates `.venv`, installs the server dependencies and builds the client if `frontend/dist/index.html` is absent. Stop with Ctrl+C. For debugging, select `.venv` as the Python interpreter before pressing F5.

When upgrading an existing checkout, stop the server and back up `data/` and `.env`. Keep the existing `.git` directory. Replace the project files and remove any stale frontend build before rebuilding. Database migrations run at startup.

## Start from source on macOS or Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-extra.txt
npm --prefix frontend ci
npm --prefix frontend run build
python dev.py
```

## Configure Gemini

Local development works with deterministic commentary and a limited set of questions before a model is configured. To enable the model, keep your existing private `.env` or copy `.env.example` to `.env` in the project root. For a Gemini project, set the following values and replace the placeholder with a private key. Use a model available to that project.

```dotenv
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
LLM_MODEL=gemini-3.1-flash-lite
LLM_API_KEY=replace_with_your_private_key
LLM_BATCH_SIZE=120
LLM_DAILY_LIMIT=480
LLM_BATCH_DAILY_LIMIT=330
LLM_RPM_LIMIT=12
```

Restart after changes. The optional Windows helper `.\setup-ai.cmd` supports Groq and OpenRouter only. Use the settings above for Gemini. Keep keys on the server. Never put secrets in the React client, a screenshot, a commit or a support log.

The sample caps assume a project with 500 requests per day and 15 per minute. Confirm your actual provider limits. At one delivery every 2.4 seconds, a 120-ball batch uses about 300 initial requests per day, even with no viewers. Retries and interactive features consume additional requests. Keep billing disabled for a free-only setup. The application limits cannot control other clients using the same key.

Check [readiness](http://127.0.0.1:8000/api/ready) for simulation status, the latest commentary source and remaining budget. `modelConfigured` only indicates configuration. Run the [provider checks](VERIFICATION.md) to validate responses. During an outage, scores continue updating. The API labels fallback commentary accurately and rejects chat when configured moderation cannot verify a message.

## Development

| Directory | Responsibility |
| --- | --- |
| `frontend/src/` | React views, event handling, accessibility, audio and styles |
| `frontend/public/` | Match artwork, local audio, icons and licence notices |
| `backend/app/` | API, simulator, storage, WebSocket hub and AI services |
| `backend/app/db/migrations/` | Ordered schema migrations for SQLite and PostgreSQL |
| `backend/tests/` and `frontend/tests/` | API, persistence, scoring and client tests |
| `tests/` | Browser, accessibility, distributed and load checks |
| `scripts/` | Provider configuration, push keys and release verification |

For live editing, run the API on port 8000 and the following commands in a second terminal. Open [Vite on port 5173](http://127.0.0.1:5173). It proxies `/api` and `/ws` to FastAPI. Rebuild with `npm --prefix frontend run build` to update the files served on port 8000.

```sh
npm --prefix frontend ci
npm --prefix frontend run dev
```

### Test logins

There are no pre-seeded public accounts or default administrator passwords. On an isolated local database, create the following synthetic accounts using **Sign up**, then use the same email and password to sign in. These credentials are examples for local testing only; do not create them on the public deployment.

| Role | Email | Example password |
| --- | --- | --- |
| Fan | `fan@example.org` | `LocalFan2026!` |
| Second fan | `second@example.org` | `LocalFan2026!` |
| Admin candidate | `admin@example.org` | `LocalAdmin2026!` |

Sign-up always creates a fan. To test administrator simulation, stop the isolated local server, run `python -m backend.app.admin admin@example.org` in its Python environment, restart and sign in again. Promotion revokes existing sessions. A normal fan cannot invoke the simulation endpoint. On the public site, evaluators can register their own fans; any necessary admin access should be provisioned privately.

The server requires passwords of 8–128 characters, including uppercase, lowercase, a digit and a special character. The signup form shows these requirements as they are satisfied.

## Match features

- **Ask the match** supports questions such as “Who has the highest strike rate?” and “Which over produced the most runs?” The server computes statistics from recorded deliveries. Unambiguous rate rankings and explicit comparisons use constrained, server-resolved queries; other questions use the validated model planner. If the provider is unavailable or chooses a wrong statistic, supported known queries fall back to the scorecard and are labelled accordingly. Voice entry depends on browser support and microphone permission.
- **Listen** starts the optional broadcast. Choose match flow, every ball or highlights. Voice and stadium volume are independent. [Audio sources](docs/AUDIO.md) explains the generated clips.
- **Offline scorecard** shows the last saved public score with its timestamp after a successful online visit to the built app.
- **Wicket alerts** work in the foreground. For background Web Push, run `python scripts/push_keys.py`, configure the printed settings and `VAPID_CONTACT`, then restart. Keep the private key outside Git. Use HTTPS or localhost and enable alerts on a supported device.

## Engineering guides

[Architecture and API](ARCHITECTURE.md) · [Test procedures](VERIFICATION.md) · [Deployment and recovery](DEPLOYMENT.md)

## Feature status

Implementation status is separate from verification on the final public URL.

| Requirement | Implementation | Verification |
| --- | --- | --- |
| M1 — Auth and roles | Signup, login, logout, scrypt, expiring bearer sessions, server-side roles | Local contract tests |
| M2 — Live feed | Persistent sequence, scorecard, extras and legal-ball run rate; looping T20 every 2.4 seconds | Local cricket, persistence and contract tests |
| M3 — Realtime | WebSocket fan-out, ordered replay before live traffic, reconnect recovery | Local 50-client load check; rerun on public URL |
| M4 — Predictions | Three buckets, atomic lock and uniqueness, 10/3/0 scoring, live rankings | Local scoring and contract tests |
| M5 — Fan chat | Per-user rate limit, realtime messages, local abuse filter and model moderation | Local contract and provider-response tests; verify real model and live chat |
| M6 — AI | Ball-scoped commentary, constrained statistics queries, out-of-scope refusal | Local validation tests and separate provider smoke tests; monitor live model coverage |
| M7 — Product quality | Responsive views, keyboard controls, loading, empty, offline and error states | Frontend tests and build; browser, keyboard and device checks required |
| G1 — Redis scaling | Two instances, shared PostgreSQL, Redis wakeups and durable event reader | Run the two-instance Compose check |
| G2 — Innings summary | Three validated highlights at innings end | Local and provider batch checks; verify live innings transition |
| Bonus — PWA, push, voice | Offline public scorecard, optional Web Push, supported-browser speech input | Requires public HTTPS and compatible-device checks; Web Push requires VAPID configuration |

## AI usage log

| AI tool or service | Use in development or runtime | Controls and verification |
| --- | --- | --- |
| ChatGPT / Codex | Assisted with implementation, refactoring, debugging, test cases, UI iterations and documentation | Source is available for inspection; contract, unit, integration and frontend checks are provided for independent verification |
| Image and audio generation | Original fictional player/stadium artwork and expressive cricket calls | Bundled locally; audio sources and third-party notices are documented in `docs/AUDIO.md` and `frontend/public/` |
| Gemini through its OpenAI-compatible API (configurable provider) | Selects ball commentary and innings highlights, plans grounded match queries and moderates chat | Validated JSON selections, server-owned statistics, restricted data scope, shared request budget, timeout and safe fallback; see `ARCHITECTURE.md` |

AI-assisted code is not a substitute for the entrant's understanding. Review the delivery/replay path, prediction transaction, auth and AI validation in the walkthrough. The model can fail or hit quota; rules-based commentary and fallback answers are labelled separately and are not counted as model output.
