import json, os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "incidents.json"

class LocalEvidence:
    def __init__(self):
        self.records = {x["id"]: x for x in json.loads(DATA.read_text())}
    def incidents(self):
        return [{"id": x["id"], "service": x["service"], "title": x["title"]} for x in self.records.values()]
    def fetch(self, incident_id, kind=None):
        row = self.records.get(incident_id)
        if not row: return []
        return [dict(e, incident_id=incident_id, service=row["service"]) for e in row["evidence"] if kind is None or e["kind"] == kind]

class HttpEvidence:
    def __init__(self):
        self.local = LocalEvidence()
        self.urls = {"metric": os.getenv("TELEMETRY_URL"), "trace": os.getenv("TELEMETRY_URL"), "change": os.getenv("CHANGE_URL"), "runbook": os.getenv("RUNBOOK_URL")}
    def incidents(self): return self.local.incidents()
    def fetch(self, incident_id, kind=None):
        kinds = [kind] if kind else ["metric", "trace", "change", "runbook"]
        out=[]
        for k in kinds:
            base = self.urls.get(k)
            if not base:
                out += self.local.fetch(incident_id, k); continue
            try:
                with urlopen(base + "/evidence?" + urlencode({"incident_id": incident_id, "kind": k}), timeout=3) as r:
                    out += json.loads(r.read().decode())["evidence"]
            except Exception:
                out += self.local.fetch(incident_id, k)
        return out
