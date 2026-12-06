# Semester Project MVP

This directory extends the original HW6 single-agent investigator into a runnable evidence-grounded incident-response MVP.

## Run without Docker

From the repository root:

```bash
python3 -m incident_response_platform.evaluate
python3 -m incident_response_platform.dashboard
```

Open `http://localhost:8000`. The local evidence fallback makes the demo run without an API key.

## Run with Docker

From the repository root:

```bash
docker compose -f incident_response_platform/docker-compose.yml up --build
```

Open `http://localhost:8000`. The dashboard retrieves telemetry, change, and runbook evidence from separate read-only containers.

## What is included

- 12 reproducible incidents across checkout, payment, catalog, and inventory services.
- Telemetry, change, runbook, and evidence-verifier agents.
- Keyword, single-agent RAG, and multi-agent comparison modes.
- A browser dashboard with cited evidence and agent trace.
- A deterministic evaluation script reporting Top-1 accuracy, citation rate, and latency.
- Docker Compose services that separate evidence sources from the dashboard.

The deterministic reasoning path is intentionally used for a repeatable classroom demonstration. An OpenAI-backed implementation can replace the cause-ranking function later while preserving the same agent and evidence interfaces.
