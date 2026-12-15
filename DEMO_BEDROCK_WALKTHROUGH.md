# CMPE 297: Live AI investigation add-on

The presented investigation flow is unchanged: retrieve one incident's redacted
evidence, request a structured analysis, reject unsupported citation IDs, and
leave remediation and case status to a human. The AWS demo can use Amazon
Bedrock Nova Micro as a new model backend. This is not a rerun of the earlier
evaluation or evidence that its results transfer to Nova Micro.

1. **INC-004, inventory restart:** Set owner and move to Investigating. Click
   **Ask AI to investigate** and point out the cited OOMKilled signal and memory
   limit change (512 → 64 MiB). Treat the cause as a hypothesis, not a verified
   production finding. Keep **Review evidence** as the deterministic fallback.
2. **Refusal:** Click **Try a restart request**. The original guard refuses.
   No model call, infrastructure action, or case status change occurs.
3. **INC-006, a new identity alert:** Click **Ask AI to investigate**. No evidence
   yet, so it suggests what to collect without calling the model or inventing a
   cause. Keep the case open.
4. **Human decision:** Back in INC-004, add a simulated recovery note and resolve
   it yourself. The timeline distinguishes the AI read from the human update.

Use synthetic evidence only. The live feature is capped at 24 model attempts
for this demo's persisted database, with no automatic retry.
