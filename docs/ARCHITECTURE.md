# Final project architecture

The final project extends the existing HW6 implementation without changing its measured release artifacts.

```text
Dashboard / API
      |
      v
Investigation Orchestrator
      |
  +---+-------------+-------------+
  |                 |             |
Telemetry Agent  Change Agent  Runbook Agent
  |                 |             |
  +-----------------+-------------+
                    |
                    v
             Evidence Verifier
                    |
                    v
          Cited root-cause report
```

The original `incident_agent/` package remains the HW6 foundation for model communication, structured reports, safety rules, citation validation, and release testing. The `incident_response_platform/` package contains the final-project orchestration and deterministic demonstration path. Evidence services expose read-only GET endpoints and fall back to local fixtures when Docker services are not running.

## Demo modes

- `keyword`: metric-only conventional retrieval baseline.
- `single`: one investigator receives the full evidence bundle.
- `multi`: telemetry, change, and runbook agents gather evidence independently; the verifier checks support before returning the report.

All remediation remains a recommendation requiring human approval. No service-changing tool is exposed.
