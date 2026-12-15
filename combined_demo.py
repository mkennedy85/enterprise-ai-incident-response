"""CMPE297 rehearsal: one local hub, two independently sourced demo catalogs."""
from argparse import ArgumentParser
from contextlib import closing
from html import escape
from pathlib import Path
import secrets
import sqlite3
from urllib.parse import parse_qs, urlsplit
import webbrowser

import incident_tracker as tracker
from incident_response_platform.evidence import LocalEvidence
from incident_response_platform.orchestrator import InvestigationOrchestrator
from seed_demo_shift import INTAKE, SCENARIOS

ROOT = Path(__file__).resolve().parent
MODES = {"multi": "Multi-agent", "single": "Single-agent", "keyword": "Keyword baseline"}
NAV = '<nav><a href="/">Demo home</a> · <a href="/tracker?id=INC-004">Tracker</a> · <a href="/investigation?id=INC-012">Source trace</a></nav>'
CSS = """*{box-sizing:border-box}body{margin:0;background:#f3f6fb;color:#10263d;font:16px/1.55 system-ui}
header,main{padding:24px max(5vw,calc((100% - 950px)/2))}header{background:#10263d;color:white}
header a{color:#cfe6ff}article{background:white;padding:18px 20px;border:1px solid #d6e0ed;border-radius:12px;margin-bottom:14px}
select,button{font:inherit;padding:7px;margin:4px 8px 8px 0;max-width:100%}a{color:#174d8e}
h1,h2,h3,p{margin:0 0 .65rem}fieldset{border:0;padding:0}code{overflow-wrap:anywhere}
.tag{padding:4px 8px;background:#e7effb;border-radius:8px;display:inline-block;margin:0 5px 5px 0}"""
TRACE = InvestigationOrchestrator(LocalEvidence())
CATALOG = TRACE.evidence.incidents()


def h(value):
    return escape(str(value), quote=True)


def frame(title, content):
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1"><title>{h(title)}</title><style>{CSS}</style>'
            f'<header>{NAV}<h1>{h(title)}</h1></header><main>{content}</main></html>')


def home():
    return frame('SRE Incident Response Demo', f'''
<article><h2>1. Follow the evidence</h2><p>Alekya’s dashboard shows telemetry, changes, and runbooks
for 12 synthetic cases. Start with INC-012 and compare the source trace across modes.</p>
<a href="/investigation?id=INC-012">Open the source-trace demo</a></article>
<article><h2>2. Work the incident</h2><p>In the separate tracker catalog, assign an owner, log updates,
and review evidence. Start with the inventory memory-limit case, INC-004.</p>
<a href="/tracker?id=INC-004">Open the offline tracker</a></article>
<p><strong>Demo data only.</strong> The two catalogs reuse IDs; record identity stays within its catalog.
The offline modes use deterministic rules and do not call a hosted model.</p>''')


def investigation(params):
    incident = params.get('id', ['INC-012'])[0]
    mode = params.get('mode', ['multi'])[0]
    run = params.get('run', [''])[0] == '1'
    options = ''.join(f'<option value="{h(x["id"])}" {"selected" if x["id"] == incident else ""}>'
                      f'{h(x["id"])} · {h(x["title"])}</option>' for x in CATALOG)
    modes = ''.join(f'<option value="{k}" {"selected" if k == mode else ""}>{h(v)}</option>' for k,v in MODES.items())
    form = f'''<article><p>Alekya Gudise’s PR #3 · synthetic catalog · deterministic, no API calls.</p>
<form method="get" action="/investigation"><fieldset><label>Incident <select name="id">{options}</select></label>
<label>Mode <select name="mode">{modes}</select></label>
<button name="run" value="1">Investigate</button></fieldset></form></article>'''
    if not run:
        return frame('Source-trace investigation', form)
    if mode not in MODES or incident not in {case['id'] for case in CATALOG}:
        return frame('Source-trace investigation', form + '<article>No valid incident and mode were selected.</article>')
    result = TRACE.investigate(incident, mode)
    trace = ''.join(f'<span class="tag">{h(s)}</span>' for s in result.get('agent_trace', [result['agent']]))
    evidence = ''.join(f'<li><code>{h(x["id"])}</code> · <strong>{h(x["kind"])}</strong> · {h(x["text"])}</li>'
                       for x in result['evidence'])
    view = '<article><h2>' + h(incident) + ' · ' + h(MODES[mode]) + '</h2>'
    view += f'<p><strong>Likely cause:</strong> {h(result["cause"])}</p><p><strong>Source trace:</strong> {trace}</p>'
    view += f'<p><strong>Evidence records shown:</strong> {len(result["evidence"])}. Review relevance before acting.</p><ul>{evidence}</ul>'
    view += f'<p>{h(result["recommendation"])}</p></article>'
    if incident == 'INC-004':
        view += '<p><a href="/tracker?id=INC-004">Compare the memory-limit example in the separate tracker catalog</a></p>'
    return frame('Source-trace investigation', form + view)


class Handler(tracker.Handler):
    route = '/tracker'
    demo_nav = '<div class="card"><a href="/">Demo home</a> · <a href="/investigation?id=INC-012">Source trace</a></div>'

    def model_enabled(self):
        return False

    def do_GET(self):
        parsed = urlsplit(self.path)
        if not self.trusted_host():
            return self.send_error(404)
        if parsed.path == '/tracker':
            return super().do_GET()
        if parsed.path == '/':
            body = home()
        elif parsed.path == '/investigation':
            try:
                body = investigation(parse_qs(parsed.query, max_num_fields=10))
            except ValueError:
                return self.send_error(400)
        else:
            return self.send_error(404)
        payload = body.encode()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(payload)


def make_server(db_path, port):
    with closing(sqlite3.connect(db_path)) as db:
        tracker.init(db)
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS combined_init (key TEXT PRIMARY KEY)")
            seeded = db.execute("INSERT OR IGNORE INTO combined_init VALUES ('shift-v1')").rowcount
            if seeded:
                for incident, (owner, state, note) in SCENARIOS.items():
                    untouched = db.execute("""UPDATE incidents SET status=?,owner=? WHERE id=? AND status='Open'
                        AND owner='Unassigned' AND (SELECT COUNT(*) FROM timeline WHERE incident=?)=1""",
                        (state, owner, incident, incident)).rowcount
                    if untouched:
                        tracker.event(db, incident, note)
                for idx, (title, service, severity) in enumerate(INTAKE, 5):
                    incident = f"INC-{idx:03d}"
                    if db.execute('INSERT OR IGNORE INTO incidents VALUES (?,?,?,?,?,?)',
                                  (incident, service, title, severity, 'Open', 'Unassigned')).rowcount:
                        tracker.event(db, incident, 'Imported synthetic demo alert. No source evidence attached.')
    server = tracker.LocalHTTPServer(('127.0.0.1', port), Handler)
    server.db_path, server.nonce = db_path, secrets.token_urlsafe(24)
    return server


def main():
    args = ArgumentParser(description=__doc__)
    args.add_argument('--port', type=int, default=8870)
    args.add_argument('--db', type=Path, default=ROOT / 'combined-demo.sqlite3')
    args.add_argument('--no-open', action='store_true')
    cfg = args.parse_args()
    with make_server(cfg.db, cfg.port) as server:
        url = f'http://127.0.0.1:{server.server_port}/'
        print(f'Combined SRE demo: {url} (Ctrl-C to stop)', flush=True)
        if not cfg.no_open:
            try:
                webbrowser.open(url)
            except webbrowser.Error:
                pass
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
