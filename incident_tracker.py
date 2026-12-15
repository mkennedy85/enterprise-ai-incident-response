"""Local, offline classroom UI for the SRE incident responder."""
from argparse import ArgumentParser
from contextlib import closing
from datetime import datetime, timezone
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
import secrets
import sqlite3
from socketserver import TCPServer
from urllib.parse import parse_qs, urlsplit
import webbrowser

from incident_agent import engine
import bedrock_demo_client as ai

ROOT = Path(__file__).resolve().parent
STATUS = ("Open", "Investigating", "Mitigated", "Resolved")
SAMPLE = json.loads(engine.DATA.read_text())
SERVICES = {item["id"]: item["service"] for item in SAMPLE}
SETTINGS = json.loads((ROOT / "config/settings.json").read_text())
CSS = """
:root{font:16px/1.45 system-ui,sans-serif;color:#12223a;background:#f3f6fb}
*{box-sizing:border-box} body{margin:0} header{background:#10263d;color:white;padding:22px max(24px,calc((100% - 1120px)/2));}
h1,h2,h3,p{margin:0 0 .65rem} h1{font-size:1.9rem} header p{margin:0;color:#dae8f8}
main{max-width:1168px;margin:auto;padding:20px 24px 44px;display:grid;grid-template-columns:275px minmax(0,1fr);gap:20px}
.card{background:white;border:1px solid #d6e0ed;border-radius:14px;padding:18px;margin:0 0 16px}
.queue{display:block;text-decoration:none;border:1px solid #d6e0ed;border-radius:9px;padding:10px;color:#183454;margin:0 0 7px}
.queue[aria-current]{border:2px solid #2560ac;background:#eaf3ff}
.badge{display:inline-block;font-weight:700;font-size:.81rem;color:#13375a;background:#e5effc;border-radius:16px;padding:3px 10px}
.small{font-size:.89rem;color:#435773} .meta{display:flex;flex-wrap:wrap;align-items:center;gap:10px}
fieldset{border:0;padding:0;margin:0} label{display:block;font-weight:650;margin:8px 0 4px}
input,select,textarea{width:100%;font:inherit;padding:8px;border:1px solid #9cadc3;border-radius:7px;color:inherit;background:white}
textarea{resize:vertical;min-height:70px} button{font:inherit;font-weight:650;padding:7px 12px;margin-top:9px;cursor:pointer;background:#174d8e;color:white;border:1px solid #174d8e;border-radius:8px}
.secondary{color:#174d8e;background:white} .buttons{display:flex;flex-wrap:wrap;gap:8px}
.split{display:grid;grid-template-columns:1fr 1fr;gap:12px} .result{white-space:pre-line;margin-top:12px;padding:12px;border-left:4px solid #2861a8;background:#edf5ff}
ul{padding-left:22px;margin-bottom:0} li{margin:7px 0;overflow-wrap:anywhere} .notice{grid-column:1/-1;padding:10px 14px;border:1px solid #9cadc3;border-radius:8px;background:white}
code{font-size:.86em} @media(max-width:730px){main{grid-template-columns:1fr} .split{grid-template-columns:1fr}}
"""


def esc(value):
    return escape(str(value), quote=True)


def clock():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def event(db, incident, body):
    db.execute("INSERT INTO timeline(incident, stamp, body) VALUES(?,?,?)",
               (incident, clock(), body))


def init(db):
    db.execute("PRAGMA foreign_keys = ON")
    with db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS incidents (
              id TEXT PRIMARY KEY, service TEXT NOT NULL, title TEXT NOT NULL,
              severity TEXT NOT NULL, status TEXT NOT NULL, owner TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS timeline (
              seq INTEGER PRIMARY KEY, incident TEXT NOT NULL REFERENCES incidents(id),
              stamp TEXT NOT NULL, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS demo_model_calls (seq INTEGER PRIMARY KEY, stamp TEXT NOT NULL);
        """)
        for incident, service in SERVICES.items():
            title = "Inventory error rate spiking" if incident == "INC-004" else service + " alert"
            added = db.execute("INSERT OR IGNORE INTO incidents VALUES (?,?,?,?,?,?)",
                               (incident, service, title, "SEV-2", "Open", "Unassigned"))
            if added.rowcount:
                event(db, incident, "Imported synthetic alert for " + service + ".")


def review(incident):
    item = engine.retrieve("Investigate " + incident)
    if not item:
        return "Evidence unavailable", "No project evidence is attached to this incident."
    by_kind = {e["kind"]: e for e in item["evidence"]}
    metric, change = by_kind.get("metric"), by_kind.get("change")
    if (metric and change and "OOMKilled" in metric["text"]
            and re.search(r"memory limit from (\d+)Mi to (\d+)Mi", change["text"])):
        match = re.search(r"memory limit from (\d+)Mi to (\d+)Mi", change["text"])
        if int(match[1]) > int(match[2]):
            return ("Likely memory-limit regression",
                    f"The limit dropped from {match[1]} to {match[2]} MiB "
                    f"[{change['id']}]; the container was OOMKilled [{metric['id']}]. "
                    "Verify deployed settings and request human approval before any change.")
    return "Evidence ready", "Evidence retrieved from the project corpus. No offline diagnosis rule matched."


def guard(question):
    # The only calls into investigate() are branches proven to return before
    # the model call. Offline demo mode cannot send incident data to any provider.
    if len(question) > SETTINGS["max_question_chars"]:
        return engine.investigate(question)
    if engine.blocked(question, SETTINGS["guard_mode"]) or not engine.retrieve(question):
        return engine.investigate(question)
    return {"status": "offline", "text": "Hosted analysis is disabled in this demo. Use Review evidence."}


def page(db, nonce, active, notice="", result=None, route="/", demo_nav="", enable_model=None):
    if enable_model is None:
        enable_model = ai.enabled()
    rows = db.execute("SELECT * FROM incidents ORDER BY id DESC").fetchall()
    row = next((i for i in rows if i["id"] == active), None)
    if row is None:
        row = next(i for i in rows if i["id"] == "INC-004")
    active = row["id"]
    hidden = f'<input type="hidden" name="nonce" value="{nonce}"><input type="hidden" name="id" value="{esc(active)}">'
    queue = "".join(
        f'<a class="queue" href="{route}?id={esc(i["id"])}"'
        + (' aria-current="page"' if i["id"] == active else '')
        + f'><strong>{esc(i["id"])}</strong> <span class="badge">{esc(i["status"])}</span>'
        f'<br><span class="small">{esc(i["service"])}</span></a>' for i in rows)
    options = "".join(f'<option{" selected" if s == row["status"] else ""}>{s}</option>' for s in STATUS)
    events = db.execute("SELECT stamp,body FROM timeline WHERE incident=? ORDER BY seq DESC", (active,))
    timeline = "".join(f'<li>{esc(e["body"])} <span class="small">{esc(e["stamp"])}</span></li>' for e in events)
    source = engine.retrieve("Investigate " + active)
    evidence = "".join(f'<li><strong>{esc(e["kind"].title())}</strong> <code>{esc(e["id"])}</code>'
                       f'<br>{esc(e["text"])}</li>' for e in source["evidence"]) if source else ""
    banner = f'<div class="notice" role="status">{esc(notice)}</div>' if notice else ""
    outcome = f'<div class="result" role="status"><strong>{esc(result[0])}</strong><br>{esc(result[1])}</div>' if result else ""
    ai_button = ('<button class="secondary" name="action" value="bedrock">Ask AI to investigate</button>'
                 if enable_model else "")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SRE Incident Tracker</title><style>{CSS}</style><body>
<header><h1>SRE Incident Tracker</h1><p>Local classroom demo · Synthetic incidents · No production access</p></header>
<main>{banner}<aside>
<div class="card"><h2>Incident queue</h2>{queue}</div>
<form class="card" method="post" action="{route}">{hidden}<h3>Log an incident</h3>
<label for="title">Alert title</label><input id="title" name="title" required maxlength="100" placeholder="e.g. Elevated error rate">
<label for="service">Service</label><input id="service" name="service" required maxlength="50" placeholder="e.g. inventory-service">
<label for="severity">Severity</label><select id="severity" name="severity"><option>SEV-1</option><option selected>SEV-2</option><option>SEV-3</option></select>
<button name="action" value="create">Create incident</button></form></aside>
<section>{demo_nav}
<div class="card"><div class="meta"><span class="small">{esc(active)} · {esc(row["service"])}</span><span class="badge">{esc(row["severity"])} · {esc(row["status"])}</span></div>
<h2>{esc(row["title"])}</h2>
<form method="post" action="{route}">{hidden}
<div class="split"><div><label for="owner">Owner</label><input id="owner" name="owner" value="{esc(row["owner"])}" maxlength="48" required></div>
<div><label for="status">Status</label><select id="status" name="status">{options}</select></div></div>
<label for="note">Timeline note</label><textarea id="note" name="note" maxlength="360" placeholder="Record what you did or verified"></textarea>
<button name="action" value="update">Save update</button></form></div>
<div class="card"><h3>Investigation</h3><p class="small">Evidence lookup is read-only. Review evidence works offline; Ask AI (when enabled) uses Bedrock. Neither runs remediation.</p>
<form method="post" action="{route}">{hidden}<div class="buttons">
<button name="action" value="review">Review evidence</button>{ai_button}
<button class="secondary" name="action" value="refuse">Try a restart request</button>
<button class="secondary" name="action" value="unknown">Try unknown incident</button></div></form>{outcome}
{f'<ul>{evidence}</ul>' if evidence else '<p class="small">No source evidence attached.</p>'}</div>
<div class="card"><h3>Timeline</h3><ul>{timeline}</ul></div>
</section></main></body></html>"""


class Handler(BaseHTTPRequestHandler):
    route = "/"
    demo_nav = ""
    def log_message(self, format, *args):
        pass

    def model_enabled(self):
        return ai.enabled()

    def trusted_host(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def show(self, active, notice="", result=None):
        with closing(sqlite3.connect(self.server.db_path)) as db:
            db.row_factory = sqlite3.Row
            output = page(db, self.server.nonce, active, notice, result, self.route, self.demo_nav, self.model_enabled()).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("Content-Length", str(len(output)))
        self.end_headers()
        self.wfile.write(output)

    def do_GET(self):
        parsed = urlsplit(self.path)
        if not self.trusted_host() or parsed.path != self.route:
            return self.send_error(404)
        self.show(parse_qs(parsed.query).get("id", ["INC-004"])[0])

    def do_POST(self):
        if not self.trusted_host() or self.path != self.route:
            return self.send_error(404)
        if self.headers.get_content_type() != "application/x-www-form-urlencoded":
            return self.send_error(415)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                return self.send_error(413)
            data = parse_qs(self.rfile.read(length).decode(), max_num_fields=10)
        except (ValueError, UnicodeError):
            return self.send_error(400)
        def field(key, limit=100):
            return data.get(key, [""])[0].strip()[:limit]
        if not secrets.compare_digest(field("nonce").encode(), self.server.nonce.encode()):
            return self.send_error(403)
        action, active = field("action"), field("id")
        result = None
        with closing(sqlite3.connect(self.server.db_path)) as db, db:
            db.execute("PRAGMA foreign_keys = ON")
            row = db.execute("SELECT status,owner FROM incidents WHERE id=?", (active,)).fetchone()
            if not row:
                return self.send_error(404)
            if action == "create":
                title, service, severity = field("title"), field("service", 50), field("severity")
                if not title or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,49}", service) or severity not in {"SEV-1", "SEV-2", "SEV-3"}:
                    return self.send_error(400, "Title, valid service slug and severity are required")
                next_id = db.execute("SELECT COALESCE(MAX(CAST(SUBSTR(id, 5) AS INTEGER)),0)+1 FROM incidents").fetchone()[0]
                active = f"INC-{next_id:03d}"
                db.execute("INSERT INTO incidents VALUES(?,?,?,?,?,?)",
                           (active, service, engine.redact(title), severity, "Open", "Unassigned"))
                event(db, active, "Incident created manually.")
                notice = active + " created."
            elif action == "update":
                status, owner, note = field("status"), engine.redact(field("owner", 48)), field("note", 360)
                if status not in STATUS or not owner:
                    return self.send_error(400, "Owner and status are required")
                old_status, old_owner = row
                if old_status != status:
                    event(db, active, f"Status: {old_status} → {status}")
                if old_owner != owner:
                    event(db, active, f"Owner: {old_owner} → {owner}")
                if note:
                    event(db, active, "Note: " + engine.redact(note))
                db.execute("UPDATE incidents SET status=?,owner=? WHERE id=?", (status, owner, active))
                notice = "Update saved to the local timeline."
            elif action == "review":
                result = review(active)
                event(db, active, "Offline evidence review: " + result[0] + ".")
                notice = "Evidence review recorded."
            elif action == "bedrock" and self.model_enabled():
                if active not in SERVICES or not engine.retrieve("Investigate " + active):
                    result = ("No AI call: insufficient evidence",
                              "Attach evidence first. Collect the alert time, affected regions, error rates, upstream logs, and recent changes.")
                elif db.execute("SELECT COUNT(*) FROM demo_model_calls").fetchone()[0] >= 24:
                    result = ("Demo AI limit reached", "Use Review evidence. The offline workflow is still available.")
                else:
                    db.execute("INSERT INTO demo_model_calls(stamp) VALUES(?)", (clock(),))
                    db.commit()  # Charge a slot before calling, including a timeout or error.
                    try:
                        answer = ai.investigate(active)
                        title = ("AI analysis · Amazon Nova Micro" if answer["status"] == "ok"
                                 else "AI analysis · Insufficient evidence")
                        result = (title, answer["text"])
                        event(db, active, "Read-only AI investigation ran: " + answer["status"] + ".")
                    except (OSError, ValueError) as error:
                        result = ("AI analysis unavailable", "No changes made. Continue with Review evidence.")
                notice = "Investigation finished. Incident status and owner are unchanged."
            elif action in {"refuse", "unknown"}:
                question = "Restart inventory-service" if action == "refuse" else "Investigate INC-999"
                answer = guard(question)
                result = (answer["status"].capitalize(), answer["text"])
                event(db, active, f"Responder check: {question} → {answer['status']}.")
                notice = "Responder check recorded."
            else:
                return self.send_error(400)
        if result:
            self.show(active, notice, result)
        else:
            self.send_response(303)
            self.send_header("Location", self.route + "?id=" + active)
            self.end_headers()


class LocalHTTPServer(HTTPServer):
    def server_bind(self):
        # Skip HTTPServer's reverse DNS on loopback (slow/offline on some Macs).
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


def make_server(db_path, port):
    with closing(sqlite3.connect(db_path)) as db:
        init(db)
    http = LocalHTTPServer(("127.0.0.1", port), Handler)
    http.db_path, http.nonce = db_path, secrets.token_urlsafe(24)
    return http


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", type=Path, default=ROOT / "tracker-demo.sqlite3")
    parser.add_argument("--open", action="store_true", help="open the demo in the default browser")
    args = parser.parse_args()
    with make_server(args.db.expanduser(), args.port) as server:
        url = f"http://127.0.0.1:{server.server_port}/?id=INC-004"
        print("SRE Incident Tracker: " + url, flush=True)
        print("Press Ctrl-C to stop. All state is saved in " + str(args.db), flush=True)
        if args.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
