# PriceWise | Member 2 backend

FastAPI serves a React/Vite client. The default demo is independent of MySQL and the scraper. It simulates purchases without payment. All offers use TRY. No machine learning is involved.

## Windows quick start

Install Git for Windows, Python 3.12 with the Python launcher and VS Code with its Python extension. Use PowerShell. Start in the parent folder where you want the project. Skip clone if you already have the repository.

```powershell
git clone https://github.com/beratyasarhasdemir/price-comparisons.git
cd price-comparisons
git switch -c feature/python-backend
code .
```

The remaining commands run from the repository root, beside package.json. Put the downloaded archive in Downloads and run the following once. If a backend folder already exists, extract elsewhere and compare before merging.

```powershell
Expand-Archive -LiteralPath "$HOME\Downloads\PriceWise-Backend.zip" -DestinationPath .
py -3.12 -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python -m pip check
python -m backend.setup_local
python -m uvicorn backend.main:app --reload
```

If PowerShell blocks activation, open Command Prompt at the same root and run `backend\.venv\Scripts\activate.bat` instead. Alternatively use `.\backend\.venv\Scripts\python.exe` in place of `python` without activation. Select that interpreter in VS Code. Use Python 3.11+ with 3.12 recommended. The checked environment was CPython 3.12 on Linux.

Open [health](http://127.0.0.1:8000/health), [Swagger](http://127.0.0.1:8000/docs), [ReDoc](http://127.0.0.1:8000/redoc) or [OpenAPI](http://127.0.0.1:8000/openapi.json). Follow [the walkthrough](DEMO_GUIDE.md) for authentication, protected calls, sockets and export. Stop with Ctrl+C. Use a single Uvicorn process. Drop `--reload` during a presentation because every reload resets memory, mock JWT validity, alerts and orders.

In a second terminal at the same root, activate again. Run the demo client only after creating an alert and opening the socket.

```powershell
.\backend\.venv\Scripts\Activate.ps1
python -m pytest backend/tests -v
python -m backend.algorithms.performance
python -m backend.demo_client --listing 12 --price 44999.00
```

## Local configuration

`backend/setup_local.py` creates `backend/.env` once from `.env.example`. It generates independent secrets using `secrets.token_urlsafe(36)`. An existing file is never overwritten. Edit that file locally and restart. Environment variables take precedence. Never put server credentials in Vite.

| Setting | Meaning |
|---|---|
| APP_NAME / APP_ENV | API title and development or production. Production rejects mock mode. |
| REPOSITORY_MODE | mock by default. mysql imports the team module and fails on a missing contract. |
| MOCK_PASSWORD | Local password for admin@example.com and demo@example.com. See the private .env file. Only used in mock mode. |
| JWT_SECRET_KEY | At least 32 random characters. HS256 is fixed. Mock signing keys also depend on per-start random bytes to prevent reused IDs accepting previous sessions. |
| ACCESS_TOKEN_EXPIRE_MINUTES | Default 60, range 1–1440. Log in again on expiry. |
| ENABLE_TCP_SERVER / TCP_HOST / TCP_PORT | Enabled on 127.0.0.1 port 9000. Only IPv4 loopback addresses are accepted. Port 0 is for tests. |
| TCP_SHARED_SECRET | Distinct random secret of at least 32 characters for the local scraper. |
| ALERT_WORKER_COUNT | 1–8, default 2. |
| ALLOWED_ORIGINS | Exact JSON array in the template. Remove deployment origins for a local-only demo and dev origins on deployment. |

## Design and ownership

| Path | Responsibility |
|---|---|
| main.py, config.py, setup_local.py | Settings, app factory, lifespan, exception responses and system routes |
| routers/catalog.py, routers/private.py | Public discovery, authentication and owner or admin operations |
| schemas.py | Pydantic v2 input validation and output filtering |
| core/security.py, dependencies.py, errors.py, meta.py | Argon2id, JWT, access checks, safe domain errors, registered service construction |
| services/accounts.py, catalog.py, orders.py, alerts.py | Business rules, CSV export and notification creation |
| repositories/interfaces.py, mock.py, adapter.py | Typed contract, snapshot-based in-memory store and synchronous MySQL module binding |
| algorithms/prices.py, performance.py | Offer ranking and reproducible timing |
| sockets/tcp.py, workers.py, hub.py, demo_client.py | Framing, bounded queue consumers, user connections and a local producer |
| tests/ | Isolated HTTP, TCP, WebSocket, concurrency, integration boundary and ranking checks |

A synchronous handler runs in FastAPI's thread pool. Dependencies retrieve services created at startup. The service reads or changes data through a repository. The response schema strips internal fields. JWT subjects identify accounts and roles are loaded from the store for each HTTP request. The live connection authenticates once and closes on token expiry. Use HTTPS and WSS outside development.

The TCP listener feeds a 512-item Queue. Workers claim alerts in the repository, then schedule sends on the ASGI loop. Shutdown stops intake, drains work and joins all threads off the loop. A slow client has a send timeout. The queue and socket registry are process-local. Delivery is best effort. Triggered flags survive disconnects, and survive restarts only in MySQL. A crash before claiming can lose queued events. No durable replay, rate limiter or refresh-token service is included. Keep the demo private.

## Team handoff

- Member 1 should follow [API_CONTRACT.md](API_CONTRACT.md) and [client.ts](client.ts). Run `npm ci` then `npm run dev` from the root after installing Node. The existing UI needs the documented wiring. Public Vercel visitors require a hosted HTTPS API.
- Member 3 should implement [DATABASE_CONTRACT.md](DATABASE_CONTRACT.md), install the team's driver, start their MySQL 8 Compose stack, then set `REPOSITORY_MODE=mysql` and restart. Verify health and repeat the demo with actual IDs, a provisioned admin and a committed scraper update. Mock accounts and the dev route disappear.
- Member 4 should follow [SCRAPER_CONTRACT.md](SCRAPER_CONTRACT.md) after committing prices.
- For the presentation see [COURSE_REQUIREMENTS.md](COURSE_REQUIREMENTS.md) and [DEMO_GUIDE.md](DEMO_GUIDE.md). [benchmark.csv](benchmark.csv) records local timings.

## Troubleshooting and submission

A missing setting usually means the setup command was skipped. For a busy port stop the other process or edit TCP_PORT on both ends. For 401 use a fresh token without an extra Bearer prefix in Swagger. For a rejected WebSocket check the exact browser origin, then the first frame. For a missing alert check listing 12, the current minimum, GET /alerts and /health. The mock PATCH alone does not emit TCP. A 503 requires checking the database connection. Swagger assets require CDN connectivity. The pinned TestClient emits an httpx deprecation warning in the tested environment.

Review and push only after checking the staged list. The backend-specific .gitignore protects credentials, caches and the local virtual environment without changing root rules.

```powershell
git status --short
git check-ignore backend/.env
git add backend
git diff --cached --name-only
git commit -m "Add FastAPI price comparison backend and integration contracts"
git push -u origin feature/python-backend
```

In GitHub choose Compare & pull request, select main as base and feature/python-backend as compare. Include test results and pending MySQL, scraper and UI checks. Request reviews from the three owners and choose Create pull request. If you lack write access, push to your own fork and use Compare across forks.
