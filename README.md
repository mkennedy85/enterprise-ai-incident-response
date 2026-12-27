# Evidence-Grounded Enterprise Incident Response

Graduate team project, CMPE 297 at San José State University.

[Offline verification workflow](https://github.com/mkennedy85/enterprise-ai-incident-response/actions/workflows/offline-ci.yml)

This project extends the original HW6 incident investigator into a runnable, evidence-grounded incident-response platform. It compares conventional keyword retrieval, single-agent investigation, and multi-agent orchestration for diagnosing synthetic enterprise incidents.

The system is read-only: it collects evidence, explains likely causes, verifies citations, and provides remediation recommendations that require human approval. It never restarts, rolls back, deletes, or reconfigures a service.

## What the project demonstrates

- 12 reproducible incidents across checkout, payment, catalog, and inventory services.
- Telemetry, change, runbook, and evidence-verifier agents.
- A multi-agent investigation orchestrator.
- Keyword and single-agent baselines for comparison.
- Cited root-cause reports with evidence verification.
- A browser dashboard for live demonstration.
- Docker Compose deployment with separate read-only evidence services.
- Automated tests and evaluation of diagnosis accuracy, citation coverage, and latency.

## Architecture

```text
Incident question
        |
        v
Investigation orchestrator
        |
  +-----+------------+------------+
  |                  |            |
Telemetry agent  Change agent  Runbook agent
  |                  |            |
  +------------------+------------+
                     |
                     v
              Evidence verifier
                     |
                     v
             Cited RCA report
```

The original `incident_agent/` package is preserved as the HW6 foundation for model communication, structured responses, safety checks, citation validation, and release testing. The final-project implementation is contained in `incident_response_platform/`.

## Requirements

- Python 3.10 or newer
- Docker Desktop and Docker Compose for the containerized demo

The deterministic semester-project demo does not require an API key. The offline verification workflow likewise needs no model credentials or paid inference; it runs unit and contract tests, validates versioned artifacts, and executes the synthetic incident evaluation. Hosted model evaluation remains a separate check.

## Run locally

From the repository root:

```bash
python3 -m unittest discover -s tests -v
python3 -m incident_response_platform evaluate
python3 -m incident_response_platform dashboard
```

Open the dashboard at:

```text
http://localhost:8000
```

Select an incident and investigation mode. The Investigate button becomes active only after both selections are made.

## Run with Docker

From the repository root:

```bash
docker compose -f incident_response_platform/docker-compose.yml up --build --force-recreate
```

Open `http://localhost:8000` after the containers start.

To inspect the services:

```bash
docker compose -f incident_response_platform/docker-compose.yml ps
```

To stop them:

```bash
docker compose -f incident_response_platform/docker-compose.yml down
```

Do not run the local Python dashboard and Docker dashboard at the same time because both use port 8000.

## Investigation modes

| Mode | Description |
|---|---|
| Keyword baseline | Uses limited metric evidence and represents conventional retrieval. |
| Single-agent RAG | One investigator receives the complete evidence bundle. |
| Multi-agent | Telemetry, change, and runbook agents gather evidence independently before verification. |

The keyword baseline is intentionally limited. A lower result demonstrates why cross-source evidence and verification are useful.

## Evaluation

Run:

```bash
python3 -m incident_response_platform evaluate
```

The evaluation covers 12 incidents and reports:

- Top-1 diagnosis accuracy
- Citation coverage
- Mean investigation latency

The evaluation uses deterministic synthetic evidence so the live demonstration is reproducible. Results should not be presented as production accuracy or real-world generalization.

## Tests

Run all tests:

```bash
python3 -m unittest discover -s tests -v
```

The test suite covers the original HW6 implementation and the semester-project extension, including:

- Incident corpus completeness
- All investigation modes
- Specialized-agent execution
- Citation verification
- Unknown-incident handling
- Read-only behavior
- Original safety and release-gate behavior

## Repository structure

```text
incident_agent/                  Original HW6 foundation
incident_response_platform/      Final semester-project implementation
tests/                            Original and final-project tests
docs/ARCHITECTURE.md              System architecture
data/                             Original HW6 evidence data
config/                           Original HW6 configuration
evidence/                         Evaluation and release evidence
submission/                       Course submission artifacts
```

## Limitations and future work

- The incident data is synthetic and locally stored.
- The current retrieval implementation is deterministic rather than embedding-based semantic RAG.
- The evidence services simulate telemetry, change, and runbook sources.
- Cost tracking and Recall@K are future evaluation additions.
- Automated remediation is intentionally out of scope for safety.

Future work includes connecting real observability and Git sources, adding semantic runbook retrieval, adding richer cost and retrieval metrics, and integrating the final-project dashboard with the team AWS deployment.

## AI-use disclosure

AI tools were used as development assistants for code organization, documentation drafting, test planning, and debugging. The team reviewed, executed, and tested the submitted code and remains responsible for understanding and explaining it.

## Original HW6 checks

The original release checks remain available:

```bash
python3 scripts/release.py --check
python3 eval_gate.py --hash
```

The original HW6 implementation and measured release artifacts were preserved while adding the final-project layer.
