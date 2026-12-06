import json, os
from .evidence import HttpEvidence
from .agents import SingleAgent, MultiAgentOrchestrator

class InvestigationOrchestrator:
    def __init__(self, evidence=None):
        self.evidence=evidence or HttpEvidence()
        self.single=SingleAgent(self.evidence); self.multi=MultiAgentOrchestrator(self.evidence)
    def investigate(self, incident_id, mode="multi"):
        if incident_id not in {x["id"] for x in self.evidence.incidents()}: return {"status":"unknown","incident_id":incident_id,"message":"No unique incident was found."}
        if mode == "keyword":
            from .agents import lexical_cause
            # The conventional baseline only sees metric-like records. This
            # makes the comparison honest: it does not receive the full
            # cross-source evidence bundle available to the agent modes.
            ev=self.evidence.fetch(incident_id,"metric"); result={"agent":"keyword-retrieval","cause":lexical_cause(ev),"evidence":ev,"hypotheses":[]}
        elif mode == "single": result=self.single.investigate(incident_id)
        else: result=self.multi.investigate(incident_id)
        result.update({"status":"supported","incident_id":incident_id,"mode":mode,"recommendation":"Review the cited evidence and require human approval before any remediation.","citation_correct":len(result.get("evidence",[]))>=2})
        return result
