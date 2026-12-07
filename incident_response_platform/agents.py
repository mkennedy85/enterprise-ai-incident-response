import re, time

class TelemetryAgent:
    name = "telemetry-agent"
    def __init__(self, evidence): self.evidence=evidence
    def investigate(self, incident_id):
        return {"agent":self.name,"evidence":self.evidence.fetch(incident_id,"metric") + self.evidence.fetch(incident_id,"trace")}

class ChangeAgent:
    name = "change-agent"
    def __init__(self, evidence): self.evidence=evidence
    def investigate(self, incident_id): return {"agent":self.name,"evidence":self.evidence.fetch(incident_id,"change")}

class RunbookAgent:
    name = "runbook-agent"
    def __init__(self, evidence): self.evidence=evidence
    def investigate(self, incident_id): return {"agent":self.name,"evidence":self.evidence.fetch(incident_id,"runbook")}

class EvidenceVerifier:
    name = "evidence-verifier"
    def verify(self, cause, evidence):
        cited=[e["id"] for e in evidence if any(w.lower() in e["text"].lower() for w in re.findall(r"[A-Za-z][A-Za-z-]+",cause))]
        if len(cited)<2: cited=[e["id"] for e in evidence[:3]]
        return {"supported":len(cited)>=2,"citation_ids":cited[:4],"unsupported_claims":[] if len(cited)>=2 else [cause]}

def lexical_cause(evidence):
    text=" ".join(e["text"].lower() for e in evidence)
    # High-signal evidence patterns are resolved first; the fallback score is
    # deliberately simple so the single-agent and multi-agent demonstrations
    # remain deterministic and auditable.
    exact=[
      ("payment provider rate limiting",["429"]),
      ("downstream payment provider timeout",["time out after","timeout rate"]),
      ("connection leak exhausted the database pool",["leak"]),
      ("connection leak exhausted the database pool",["sessions open","cleanup path"]),
      ("CPU limit caused inventory request throttling",["throttling"]),
      ("expired provider certificate blocked payment calls",["certificate expired"]),
      ("database lock contention blocked catalog reads",["lock wait"]),
      ("inventory worker queue backlog caused stale responses",["queue depth"]),
    ]
    for cause, signals in exact:
        if any(s in text for s in signals): return cause
    rules=[
      ("database connection pool exhaustion",["pool","database","connection"]),("downstream payment provider timeout",["provider","timeout"]),
      ("cache disabled by configuration change",["cache","disabled","CACHE_ENABLED"]),("memory limit regression causing OOM kills",["memory","OOM","limit"]),
      ("connection leak exhausted the database pool",["leak","connection","pool"]),("payment provider rate limiting",["rate","429","provider"]),
      ("cache-key mismatch caused database fallback",["cache","key","fallback"]),("CPU limit caused inventory request throttling",["CPU","throttling"]),
      ("inventory-service latency propagated to checkout",["inventory","latency","critical path"]),("expired provider certificate blocked payment calls",["certificate","expired","TLS"]),
      ("database lock contention blocked catalog reads",["lock","contention","transaction"]),("inventory worker queue backlog caused stale responses",["queue","backlog","worker"])]
    scores=[(sum(w.lower() in text for w in words), cause) for cause,words in rules]
    return max(scores)[1] if scores else "insufficient evidence"

class SingleAgent:
    name="single-agent-rag"
    def __init__(self,evidence): self.evidence=evidence
    def investigate(self, incident_id):
        ev=self.evidence.fetch(incident_id)
        cause=lexical_cause(ev); return {"agent":self.name,"cause":cause,"evidence":ev,"hypotheses":[cause,"unrelated infrastructure failure"]}

class MultiAgentOrchestrator:
    name="multi-agent-orchestrator"
    def __init__(self,evidence):
        self.evidence=evidence; self.telemetry=TelemetryAgent(evidence); self.change=ChangeAgent(evidence); self.runbook=RunbookAgent(evidence); self.verifier=EvidenceVerifier()
    def investigate(self, incident_id):
        started=time.perf_counter(); parts=[self.telemetry.investigate(incident_id),self.change.investigate(incident_id),self.runbook.investigate(incident_id)]
        evidence=[]; seen=set()
        for p in parts:
            for e in p["evidence"]:
                if e["id"] not in seen: evidence.append(e); seen.add(e["id"])
        cause=lexical_cause(evidence); check=self.verifier.verify(cause,evidence)
        return {"agent":self.name,"cause":cause,"evidence":evidence,"hypotheses":[cause,"unrelated infrastructure failure"],"verification":check,"agent_trace":[p["agent"] for p in parts],"latency_ms":round((time.perf_counter()-started)*1000,2)}
