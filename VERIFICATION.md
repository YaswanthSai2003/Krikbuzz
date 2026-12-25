# Verification

Run commands from the project root with the project Python environment active. In Windows PowerShell, substitute `.\.venv\Scripts\python.exe` for `python` if the environment is inactive.

## Automated checks

```sh
python -m unittest discover -v
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run build
```

The Python suite covers API contracts, roles, scoring, prediction locking, recovery, moderation, AI validation and batch accounting. Provider tests use controlled responses. The frontend tests cover event ordering, commentary updates and audio scheduling. The build type-checks the client and generates the offline service worker.

## Running service

Start the app and run this command from another terminal. On Windows, `.\verify.cmd` runs the Python tests followed by this check.

```sh
python -m scripts.release_check --local --base http://127.0.0.1:8000
```

The check verifies health, the web app, service worker, simulation, REST replay, rankings and roster handling. It opens 50 WebSockets, samples ten deliveries per connection and reconnects with an older cursor. It skips hosted inference when the local model is disabled. With a model configured, wait for the first batch and ten additional deliveries before running it.

## Provider checks

These commands contact the configured model and consume the provider's quota outside the server's runtime counters. Check the account limits first. Stop your local simulator before running smoke tests to avoid competing with its batch requests. Space the runs across separate minutes on a limited account.

```sh
python -m scripts.check_model --batch
python -m scripts.check_model --questions
python -m scripts.check_model
```

Check that all requested delivery selections validate, the recap has three distinct highlights, and grounded questions pass. The question check reports statistical accuracy separately from model-backed answers. A correct scorecard fallback is not counted as a verified provider response. Check an unsupported prediction and confirm refusal. During live play, inspect the `source` field for recent settled deliveries. A fallback line keeps the feed readable but does not demonstrate model coverage.

## Browser and accessibility

Build the client first. The browser test starts its own temporary server and database. The accessibility check uses a running local app. The separate `.qa` directory keeps axe-core out of application dependencies.

```sh
python -m pip install playwright
python -m playwright install chromium
python tests/e2e/browser_check.py
npm install --prefix .qa --no-save --no-package-lock axe-core@4.14.1
python tests/accessibility/check.py --axe .qa/node_modules/axe-core/axe.min.js
```

On a phone, check both innings at widths from 320 to 430 CSS pixels. Verify that six legal slots fit and extras scroll inside the strip. Follow a wicket, an over ending and a delayed commentary update. Check that reading older deliveries preserves scroll position. Test keyboard navigation, screen-reader announcements, zoom, reduced motion, dark mode and microphone denial. After an online visit, disconnect and reload the saved scorecard.

## Public release

Use [the deployment guide](DEPLOYMENT.md) to verify two instances, HTTPS and the externally accessible URL. From a separate machine, run the release check without `--local` against the actual origin. Clock calibration uses /api/clock and client monotonic time; the test checks the conservative maximum against the original one-second requirement. Check prediction locking and settlement with two independent accounts. Exercise chat delivery, HTTP 422 for abuse and HTTP 429 after five attempts in ten seconds. Check push notifications and voice on compatible devices.

## Scope of the final local build check

| Check | Result |
| --- | --- |
| Python unit, integration and contract tests | 69 passed |
| Frontend tests | 16 passed |
| TypeScript and Vite production build | Passed |
| HTTP release checks | Passed: exact health response, built React app, service worker, simulator, demo match, REST replay, leaderboard, unauthorized simulation and unknown-player refusal |
| WebSocket fan-out (SQLite, loopback) | 50 clients, 500 delivery observations; p50 3.6 ms, p95 6.4 ms, maximum 8.5 ms |
| Simulator interval | Maximum observed 2,402 ms |
| WebSocket reconnect | All ten missed balls replayed in order, followed by a live ball |

The above was measured in an isolated local environment without external model requests. Chromium could not start in that environment because the browser executable was missing; this is not a successful browser test. Docker, external network latency, a real public deployment and physical-device behavior were not verified by this run. A successful provider smoke test alone does not establish continuous model coverage.

The developer separately reported a successful Gemini question check (8/8 grounded statistical answers, 8/8 model-backed flexible questions and a passing refusal guard) and batch check (120/120 delivery selections and the innings recap check passed). These were run on the developer's local environment with private provider credentials. Re-run the provider checks and inspect recent live commentary on the deployed service before submission.

## Submission checklist

- [ ] Create or use the genuine public contest repository created after 21 Dec, 12 AM IST. Retain actual development commits; do not invent or backdate them.
- [ ] Review the staged files and all existing Git history for secrets. Keep `.env`, local databases, private keys, virtual environments, dependencies and generated builds out of the repository.
- [ ] Include README.md and ARCHITECTURE.md with the setup, environment example, test-account instructions, feature status, AI use, architecture diagram, data model and trade-offs.
- [ ] Complete the public HTTPS deployment with persistent storage and automatic restart. Confirm the host remains available without an active developer session through 31 Jan.
- [ ] Verify the actual public origin using the release check, two independent fan accounts and an incognito browser. Confirm model-backed commentary and Q&A, real moderation, prediction scoring, reconnect and the requested bonus features on supported devices.
- [ ] Verify the public repository and live links before submitting. Review the implementation and prepare to explain the code and its limitations in the walkthrough.
