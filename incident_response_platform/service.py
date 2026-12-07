import json, os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

DATA=json.loads((Path(__file__).parent/"data"/"incidents.json").read_text())
SOURCE=os.getenv("SOURCE","telemetry")
KINDS={"telemetry":["metric","trace"],"change":["change"],"runbook":["runbook"]}
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q=parse_qs(urlparse(self.path).query)
        if self.path.startswith("/health"): self.send_json({"status":"ok","source":SOURCE}); return
        if self.path.startswith("/evidence"):
            iid=q.get("incident_id",[""])[0]; kind=q.get("kind",[None])[0]
            allowed=KINDS.get(SOURCE,[]); rows=[]
            for item in DATA:
                if item["id"]==iid:
                    rows=[dict(e,incident_id=iid,service=item["service"]) for e in item["evidence"] if e["kind"] in allowed and (kind is None or e["kind"]==kind)]
            self.send_json({"evidence":rows}); return
        self.send_json({"error":"not found"},404)
    def send_json(self,obj,status=200):
        data=json.dumps(obj).encode(); self.send_response(status); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data)
    def log_message(self,*args): pass
HTTPServer(("0.0.0.0",int(os.getenv("PORT","8001"))),Handler).serve_forever()
