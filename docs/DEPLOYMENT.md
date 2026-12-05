# Deployment and operations runbook

## Local setup
Follow README. On Windows CMD use `.venv\Scripts\activate.bat`, not PowerShell activation. Use one Uvicorn worker and omit `--reload` for demos. On macOS/Linux change activation path. The app creates its initial schema on first run. SQLite data lives under `data/voiceflow.db` by default. API contract is `/openapi.json`; interactive Swagger UI is intentionally disabled to avoid external CDN scripts under the strict CSP.

## Local Docker (configuration supplied; not run here)
Install Docker Engine/Desktop and Compose V2. Copy `.env.example` to `.env`; retain `APP_ORIGIN=http://127.0.0.1:8000` and demo mode initially.

```sh
docker compose config --quiet
docker compose up -d --build
docker compose exec app python manage.py create-user admin
docker compose logs -f app
```

Browse localhost:8000. Use `docker compose down` to stop (do not add `-v`, which removes data). For React use `Dockerfile.react` via the `build.dockerfile` override after npm verification.

## HTTPS + PostgreSQL single-node pilot (unverified template)
1. Provision a Linux VM with Docker, firewall, persistent storage and a DNS A/AAAA record you control. Allow inbound 443/80 and restricted SSH; do not expose DB or backend ports. Confirm provider data-processing region and agreement before real data use. Use synthetic data only until approved.
2. Copy `.env.example` to `.env`; generate a unique hex password (e.g. `openssl rand -hex 32`), set `POSTGRES_PASSWORD`, `DOMAIN=voice.example.com`, `DATABASE_URL=postgresql+psycopg://voiceflow:YOUR_HEX_PASSWORD@db:5432/voiceflow`. Percent-encode special characters if not using hex. Compose sets `APP_ORIGIN=https://...`, secure cookies. Keep `.env` mode 0600. Never print the resolved Compose config in logs.
3. Start in demo mode. `docker compose -f compose.production.yaml config --quiet` then `docker compose -f compose.production.yaml up -d --build`. Create a user with `docker compose -f compose.production.yaml exec app python manage.py create-user admin`. TLS certificate requires working public DNS and ports. Verify `/health` and `/ready` and login. Run browser and PostgreSQL tests before enabling live mode. Compose starts one app worker intentionally.
4. For live mode configure provider credentials and budgets in `.env`, then recreate app with `docker compose -f compose.production.yaml up -d --force-recreate app`. Confirm mode and run opt-in `tests/live_voice.py` on non-sensitive data. Do not expose a public signup endpoint or publish credentials.
5. PostgreSQL schema bootstraps with SQLAlchemy `create_all`, not an Alembic migration history. Upgrade strategy: take backup, apply a reviewed migration in staging, validate and only then upgrade production. Add Alembic before schema evolution. Never assume `create_all` updates columns.

## Health, logs, triage
- `/health`: liveness, mode; `/ready`: database connectivity.
- `docker compose ... logs --tail 100 app`: structured request ID, method, HTTP status and duration. Provider exceptions are sanitized; do not add transcript or credentials to logs. Browser network inspector can identify status and request IDs. For a provider 401, verify key and project permissions; for 429, provider rate limit/budget; for no speech, verify recording device/permission/sample rate. Never retry paid calls blindly.
- WebSocket uses cookie auth, strict origin, explicit consent, frame caps, backpressure and turn timeout. On disconnect retry as a *new* voice turn; don't claim audio replay. Text request idempotency replays stored outcome without speech audio; reuse request ID only for same input. On app crash a processing turn may remain; review via history, do not rerun automatically.
- Latency dashboard is not external telemetry. Add OpenTelemetry and independent monitors in future. `p95` is nearest-rank over latest 1000 retained turns.

## Backups and restoration
SQLite: stop app, copy the DB and associated WAL/SHM files together if present, or use Python sqlite3 online backup API. Restore to a clean location and run `PRAGMA integrity_check`. Never copy just a live SQLite database file without its WAL. Postgres pilot: `docker compose -f compose.production.yaml exec -T db pg_dump -U voiceflow -d voiceflow -Fc > voiceflow.dump` on Linux. Restore into a separate staging database with pg_restore, validate user counts and test workflows, then plan controlled recovery. Encrypt backups; restrict access; retention policy must cover backup copies. Test restores before relying on them.

## Release gates
1. Unit/integration + HTTP + browser + React build + provider tests all pass; dependency and image scans reviewed.
2. Postgres concurrency/transaction and data deletion/backup restoration tests pass.
3. Live STT/TTS and optional LLM test measured against consented test set; document latency, WER, cost, failures and limits.
4. Security review, PII handling, vendor agreements and region settings approved. Budget caps and alerting configured externally.
5. Staging smoke and rollback rehearsal complete, version/tag recorded. No claim of production readiness until these gates have evidence.
