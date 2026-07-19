# Project Argus / EngineerPulse Status

Last updated: 2026-07-19

## Current State

The repository is a working prototype with three major tracks:

- Local dashboard and AI gateway: mostly implemented in `server.js` and static HTML pages.
- GitHub repository analysis and saved reports: fully implemented and backed by local JSON files.
- DevOps telemetry ingestion and analytics: operational end-to-end, with all database/queue/payload mismatches resolved.

The project is now a functional Phase 2 prototype. The UI, AI demo paths, repository analysis, saved reports, and webhook-to-analytics telemetry pipeline are all fully usable locally.

## What Works Now

- `npm start` or `npm run dev` starts `server.js` on `http://localhost:3000`.
- Static dashboard pages are served from the project root.
- `/api/health` checks whether local Ollama is reachable.
- `/api/generate`, `/api/chat`, `/api/code-review`, `/api/brag-doc`, `/api/sentiment`, `/api/chart`, and `/api/executive-chat` call local Ollama.
- Executive chat sessions can be saved, listed, loaded, deleted, autosaved, and keyword-searched under `data/exec_sessions/`.
- `/api/analyze-repo` can scan public GitHub repositories and calculate approximate function metrics.
- `/api/reports/save`, `/api/reports/list`, `/api/reports/:id`, and `/api/reports/:id/fetch-contributors` support saved repository analysis reports under `data/reports/`.
- `reports.html` and `analyze.html` provide the UI path for repository analysis and saved reports.
- Docker Compose defines RabbitMQ, MongoDB, ingestion, and analytics services.
- `ingestion-service` accepts GitHub and Jira webhooks, resolves identities, stores raw events, and publishes messages to the unified `events` RabbitMQ exchange.
- `analytics-engine` successfully consumes from the `analytics_queue` bound to the `events` exchange. It queries MongoDB for full event payloads using the published ID (resolving previous payload mismatch issues), computes metrics, and persists them back to MongoDB.
- Smoke test script (`test_pipeline.py`) validates the end-to-end telemetry pipeline by sending mock webhooks and asserting database records.

## Partially Working / Scaffolded

- `ast_parser.py`, `sonar_client.py`, and parts of `velocity_calc.py` are placeholders or mock integrations.
- Dashboard pages render polished views, but much of their data is fixture/demo data rather than live MongoDB metrics.
- Executive session search is keyword search, not vector RAG.

## Blockers Resolved

1. **RabbitMQ mismatch**:
   - Aligned exchange name to `events` (topic type) in both `ingestion-service` and `analytics-engine`. The analytics engine binds `analytics_queue` to `events` with `#` routing key.

2. **MongoDB environment mismatch**:
   - `ingestion-service/db.js` now reads `process.env.MONGO_URI` first, preventing fallback to localhost when running inside Docker Compose.

3. **MongoDB database mismatch**:
   - Both `ingestion-service` and `analytics-engine` now share the database name `pulse_datalake`. The python service automatically parses this name from the `MONGO_URI` or defaults to it.

4. **Analytics payload mismatch**:
   - Ingestion publishes only the event ID in RabbitMQ messages to keep the event bus light.
   - The Analytics engine `callback` now queries the MongoDB `raw_events` collection to load the full payload by `bson.ObjectId(event_id)`.

5. **Saved report chat mismatch**:
   - Updated `POST /api/reports/:id/chat` context generation logic to support the new schema keys (`filePath`, `codeSmells`, `complexity.cyclomatic`) while preserving backwards compatibility.

## Operational Notes

- Main app: `npm start` (port `3000`)
- Ingestion service port: `3001`
- RabbitMQ ports: `5672` and management UI `15672`
- MongoDB port: `27017`
- Ollama target: `http://localhost:11434`
- Default model in `server.js`: `qwen3.5:9b`
- Fast chart/executive model path: `qwen3.5:4b`
- Smoke test: run `python3 test_pipeline.py` (requires services to be running)

## Status Summary

- UI prototype: usable
- AI gateway: usable with local Ollama
- Repository analysis: usable for public GitHub repositories
- Saved reports: fully usable, report-chat schema mismatch fixed
- Executive session storage: usable for local/demo use
- Webhook ingestion: fully operational
- Analytics engine: operational, successfully processing events end-to-end
- Production readiness: prototype stage, but telemetry pipeline is working
