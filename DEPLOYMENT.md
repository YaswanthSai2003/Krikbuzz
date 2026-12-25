# From a local checkout to a live match

No remote account is provisioned by these scripts. Test only on infrastructure you control. Keep development data separate from the public service.

## 1. Run two instances locally

Install Docker with Compose v2. In a Python environment with the extra dependencies installed, run the following from the project root. For a no-cost test use a clean checkout with no keys in the environment. The configuration script creates a private local database password if missing.

```sh
python scripts/configure.py
docker compose up --build --wait
python tests/e2e/two_instances.py
python -m scripts.release_check --local --base http://127.0.0.1:8001
```

The two FastAPI processes serve the same built React client on localhost ports 8001 and 8002. They share PostgreSQL and use Redis to wake the event readers. The test creates a synthetic fan and chat messages. Use it on an isolated test deployment only. It requires two subscribers, verifies a login across processes and checks that both streams see identical deliveries. If a model is configured the test uses real moderation requests.

Stop with `docker compose down`. Keep the named data volume. The local SQLite file and PostgreSQL store are independent. There is no automatic transfer of users or scores between them.

## 2. Public deployment option

Use a Linux host with Docker Compose, an assigned public hostname and persistent disk. It must stay awake with no traffic. Point DNS at the host, allow HTTP and HTTPS and keep the app, database and Redis ports private.

1. Clone the reviewed repository on the host. Install Python and python-dotenv for the configuration helper, or provision the environment through the host's secret management.
2. Run `python scripts/configure.py` once, then edit the private `.env` on that host. Preserve the PostgreSQL password on every restart. Use the actual hostname for `SITE_ADDRESS`, for example `match.example.org`. Set `APP_ENV=production` and supply the three tested LLM settings. The API refuses production startup without a model. Use an HTTPS provider endpoint. For a free-tier Gemini project, keep billing disabled, use the README batch settings and run the full batch check before starting production. Both app instances must use the same model and budget configuration. Quotas and hosting availability are independent of the app.
3. If using Web Push, mount a private key at `/srv/data/vapid.pem` through the existing read-only data mount. Set `VAPID_PRIVATE_FILE=data/vapid.pem` and confirm UID 10001 can read the key, keeping access limited. Supply the corresponding public key and contact on both instances.
4. Run `docker compose --profile public up --build -d --wait`. Caddy serves the site over HTTPS, forwards WebSocket upgrades and routes health-checked traffic to both app instances. The proxy trust setting assumes only Caddy and trusted local clients can contact those API ports. Never expose 8001 or 8002 directly to the Internet.
5. Confirm both instances are healthy with `docker compose ps`. Inspect `docker compose logs --tail=100 first second edge` locally. Avoid sharing logs containing personal data.

The browser, REST contract and WebSocket must all resolve on the same public origin. A standalone frontend host without API and WebSocket forwarding cannot serve the full match centre.

## 3. Verify the candidate

From a separate machine, substitute your actual origin in the following command. It reads public data, checks match questions and opens 50 sockets. The test calibrates against /api/clock before and after sampling, reports clock uncertainty, and requires a conservative maximum latency below one second. In a multi-instance deployment the servers must still share synchronized clocks. It will fail for an unconfigured model, fallback-only commentary, gaps, slow delivery or incorrect contract responses.

```sh
python -m scripts.release_check --base https://match.example.org
```

Run after the first batch completes and at least ten new model-backed balls have arrived. Verify the final link from a signed-out mobile browser too. In two profiles, create different fans, try duplicate picks and a pick after the first attempted ball, inspect settlement, send chat, verify refusal of abuse and check unsupported questions. Drop the network and observe ordered recovery. Test the offline card, push and voice on actual devices.

## 4. Operate and recover

Monitor the public health and readiness URLs, sequence advancement, per-ball gaps, remote tail latency, database growth, provider usage and fallback rate. Keep an external uptime check and alerts. A healthy database does not guarantee valid AI output. At the simulator cadence the model, network and disk budgets matter even without users.

Back up PostgreSQL and the private environment separately. Test restoration on an isolated database. Rebuild an app instance at a time and check that the match continues without a sequence reset. Keep database and certificate volumes across redeployments. Never run a volume-deleting cleanup against the live project.

For a rollback, deploy the previous reviewed Git commit using the same volumes after checking migration compatibility. The migration runner only applies new numbered SQL files. Never edit historical files after they have been applied.
