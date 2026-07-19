# Project Argus / EngineerPulse Analysis Report

Last updated: 2026-07-18

## Executive Summary

Project Argus is a prototype engineering intelligence platform. The repository currently combines a static dashboard UI, an Express/Ollama AI gateway, a GitHub repository analysis tool, JSON-backed saved reports, executive chat session storage, and early ingestion/analytics microservices for DevOps telemetry.

The strongest implemented area is the local UI plus `server.js` API layer. It can serve the dashboard pages, proxy streaming AI calls to local Ollama, analyze public GitHub repositories with heuristic function parsing, persist analysis reports under `data/reports/`, fetch GitHub contributor stats for saved reports, and provide report-specific AI chat.

The event-driven ingestion path is scaffolded but not end-to-end functional yet. GitHub and Jira webhooks are accepted and written to MongoDB by the ingestion service, but RabbitMQ exchange names do not line up between ingestion and analytics, and the analytics service expects payload details that the ingestion service does not publish.

## Implemented Components

### Root Backend: `server.js`

`server.js` is the main local application server on port `3000`.

Implemented responsibilities:

- Serves static HTML pages from the project root.
- Proxies local Ollama requests from `http://localhost:11434`.
- Streams AI responses via Server-Sent Events for generation, chat, code review, brag documents, function analysis, and report chat.
- Provides health and model discovery endpoints.
- Stores executive chat sessions as JSON files under `data/exec_sessions/`.
- Performs keyword-based session search across saved executive chat history.
- Analyzes GitHub repositories from a URL with the GitHub API.
- Fetches raw source files from GitHub and extracts functions using regex-based parsers for JavaScript, TypeScript, Python, Java, Go, Rust, Ruby, C/C++, C#, PHP, Swift, and Kotlin.
- Calculates approximate cyclomatic complexity, brace nesting depth, parameter count, function length, smell counts, and repository health score.
- Saves and lists repository analysis reports under `data/reports/`.
- Fetches contributor stats from GitHub and merges them into saved report JSON.

Important API endpoints:

- `GET /api/health`
- `GET /api/models`
- `POST /api/generate`
- `POST /api/brag-doc`
- `POST /api/sentiment`
- `POST /api/code-review`
- `POST /api/chat`
- `POST /api/chart`
- `POST /api/executive-chat`
- `POST /api/exec-sessions/save`
- `PUT /api/exec-sessions/autosave`
- `GET /api/exec-sessions/list`
- `POST /api/exec-sessions/search`
- `POST /api/analyze-repo`
- `POST /api/analyze-function-ai`
- `POST /api/reports/save`
- `GET /api/reports/list`
- `GET /api/reports/:id`
- `DELETE /api/reports/:id`
- `POST /api/reports/:id/fetch-contributors`
- `POST /api/reports/:id/chat`

### Static Frontend

The UI is built as standalone HTML pages rather than the Next.js/React frontend described in `p.md`.

Current pages:

- `index.html`: main pipeline/dashboard entry view.
- `pipelines.html`: pipeline health, event activity, and operational views using mostly static/mock data.
- `insights.html`: AI insight and brag-document interface; calls `/api/health` and `/api/brag-doc`.
- `impact.html`: velocity-vs-quality impact matrix view.
- `team.html`: team/developer roster and metrics view.
- `console.html`: AI console and executive bot surface.
- `analyze.html`: GitHub repository analysis workflow.
- `reports.html`: saved analysis report browser and report chat workflow.
- `config.html`: configuration/settings view.
- `vendor/chart.js`: local Chart.js bundle used by report pages.

Most dashboard metrics shown in the HTML are still fixture/demo data. The UI does not yet read live MongoDB analytics metrics.

### Repository Analysis and Saved Reports

The repository analysis feature is functional enough for public GitHub repositories:

- `POST /api/analyze-repo` fetches repository metadata, the default branch, a recursive file tree, and up to 100 code files.
- Function extraction is heuristic, not AST-backed.
- Saved reports are JSON documents in `data/reports/`.
- Existing report samples include analysis for `abinav-tl-240701008/CRM`.
- `reports.html` can list, load, and visualize saved reports.

Known issue: `POST /api/reports/:id/chat` builds some context using old field names (`fn.file`, `fn.smells`, and scalar `fn.complexity`) while saved reports use `filePath`, `codeSmells`, and `complexity.{cyclomatic,nestingDepth,paramCount}`. This can make report chat context incomplete or misleading until those field references are corrected.

### Executive AI Chat

There are two executive chat paths:

- `POST /api/executive-chat` in `server.js` asks Ollama for executive analysis and optional Chart.js JSON.
- `execbot.py` asks Ollama to generate Python, executes the code locally with pandas/numpy/matplotlib, captures stdout, and returns any matplotlib image as base64 JSON.

`server.js` also persists executive sessions and provides keyword search. This is called "RAG" in comments, but it is currently keyword matching over saved JSON sessions rather than vector retrieval.

### Ingestion Service

The Node ingestion service under `ingestion-service/` runs on port `3001`.

Implemented behavior:

- `POST /webhooks/github` accepts GitHub webhook payloads.
- `POST /webhooks/jira` accepts Jira webhook payloads.
- `identity.js` resolves GitHub/Jira users to anonymized `employee_uuid` records in MongoDB.
- Raw webhook payloads are stored in MongoDB collection `raw_events`.
- Compact event summaries are published to RabbitMQ.

Important implementation details:

- `db.js` uses `MONGO_URL` and database `pulse_datalake`.
- `docker-compose.yml` passes `MONGO_URI`, not `MONGO_URL`, to `ingestion-service`.
- Because of that variable mismatch, the service will fall back to `mongodb://root:rootpassword@localhost:27017` inside Docker instead of using the `mongodb` container host unless fixed.

### Analytics Engine

The Python analytics engine under `analytics-engine/` is scaffolded.

Implemented behavior:

- Connects to RabbitMQ.
- Declares `github_events` and `jira_events` exchanges.
- Declares and consumes `analytics_queue`.
- Processes GitHub `pull_request` events and Jira `issue_updated` events.
- Writes calculated metrics to MongoDB collection `metrics`.

Current limitations:

- `ast_parser.py` returns a fixed mock complexity delta.
- `sonar_client.py` returns fixed mock SonarQube metrics.
- `velocity_calc.py` expects the original Jira payload, but the ingestion service publishes only a compact event summary without the `payload` field.
- MongoDB database selection is inconsistent: the analytics engine connects to `engineerpulse`, while Docker and ingestion use `pulse_datalake`.
- RabbitMQ exchange names are inconsistent with ingestion: ingestion publishes to `events`; analytics consumes from `github_events` and `jira_events`.

## Architecture Observed in the Repository

Current implemented flow:

1. Static frontend pages are served by `server.js`.
2. UI AI actions call `server.js`.
3. `server.js` calls local Ollama.
4. GitHub repository analysis calls GitHub APIs directly from `server.js`.
5. Analysis reports and executive sessions are written to local JSON files.
6. Webhook ingestion writes raw events to MongoDB and publishes compact messages to RabbitMQ.
7. Analytics is intended to consume RabbitMQ messages and write metrics to MongoDB, but the exchange/database/payload mismatches prevent a clean end-to-end pipeline.

Intended architecture from `p.md`:

1. Webhooks from GitHub, GitLab, Jira, and CI/CD.
2. Identity resolution and anonymization.
3. Raw event storage in a data lake.
4. Anti-gaming analytics using AST parsing, SonarQube, and velocity calculations.
5. AI/RAG layer for PR sentiment, brag docs, blindspot detection, and evidence-backed manager workflows.
6. Human-in-the-loop dashboard.

The implementation is currently between Phase 1 and Phase 2, with a separate functional repo-analysis feature that goes beyond the original milestone descriptions.

## Main Gaps and Risks

1. RabbitMQ exchange mismatch: `ingestion-service/rabbitmq.js` publishes to `events`, but `analytics-engine/main.py` binds to `github_events` and `jira_events`.
2. MongoDB env var mismatch: ingestion reads `MONGO_URL`, while Docker provides `MONGO_URI`.
3. MongoDB database mismatch: ingestion uses `pulse_datalake`; analytics uses `engineerpulse`.
4. Analytics message shape mismatch: analytics expects fields such as Jira `payload`, but ingestion publishes a compact event summary without payload details.
5. Analytics calculations are placeholders: AST, SonarQube, and defect tracking are mock implementations.
6. Report chat field mismatch: saved report schema and report chat context builder use different field names.
7. Static UI data: most dashboard views still render fixture data rather than live metrics from MongoDB.
8. Security posture is development-only: broad CORS, filesystem JSON storage, simple header/query based executive authorization, and local code execution in `execbot.py`.
9. No automated test suite is configured for the main server or microservices.

## Recommended Next Work

Priority 1: Make telemetry flow end to end.

- Use one RabbitMQ exchange contract across ingestion and analytics.
- Use one MongoDB environment variable and one database name across services.
- Include enough event payload data for analytics to calculate velocity and quality metrics, or have analytics fetch raw events from MongoDB by event id.
- Add a small local smoke test for GitHub and Jira webhook ingestion through analytics metric creation.

Priority 2: Fix report chat context.

- Update `/api/reports/:id/chat` to use `filePath`, `codeSmells`, and `complexity.cyclomatic`.
- Add a regression check using one existing JSON report from `data/reports/`.

Priority 3: Replace mock analytics.

- Implement real diff retrieval for pull requests.
- Replace the fixed AST parser result with real parser or structured diff metrics.
- Wire SonarQube calls behind a real token/config path and handle unavailable Sonar gracefully.
- Store metrics in a schema that the dashboard can query.

Priority 4: Connect UI to live data.

- Add API endpoints for latest events, pipeline health, impact matrix points, team metrics, and insight evidence.
- Replace fixture data in the HTML pages incrementally.

Priority 5: Harden executive features.

- Replace static `AUTHORIZED_USERS` and `X-User-Id` authorization with real auth.
- Sandbox or remove arbitrary Python execution for production use.
- Move session/report storage from local JSON to a database if multi-user access is needed.

## References

- [Kutty Koncepts Industry Internship Report](file:///home/abinav/Projects/Project%20Argus/Kutty_Koncepts_Internship_Report.md) - The foundational internship report describing the system requirements, design, and implementation process for AI-assisted educational resource systems.

