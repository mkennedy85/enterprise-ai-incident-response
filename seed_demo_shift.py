"""Populate the tracker with a synthetic on-call shift using normal app forms."""
import argparse
import base64
import html
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


SCENARIOS = {
    "INC-001": ("Checkout on-call", "Investigating",
                "Demo triage: p95 rose from 200 to 800 ms. DB acquire spans dominate, and the deploy cut the connection pool from 20 to 2. Ask the database owner to verify capacity before changing it."),
    "INC-002": ("Payments on-call", "Mitigated",
                "Demo handoff: provider calls timed out after 5 s, with no deploy in the incident window. In this simulation the team paused retries; checkout remained usable. Keep monitoring and leave the incident open until provider recovery is verified."),
    "INC-003": ("Catalog on-call", "Resolved",
                "Demo closeout: cache hit rate dropped from 95% to 0% after the cache was disabled. In the simulation the on-call restored caching and confirmed cache hits and database traffic recovered."),
}
INTAKE = (
    ("Notification delivery backlog", "notification-service", "SEV-3"),
    ("Sign-in availability drops across regions", "identity-service", "SEV-1"),
)


class SameOriginRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(req.full_url)[:2] != urlsplit(newurl)[:2]:
            raise RuntimeError("Refusing a cross-origin redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8765/")
    parser.add_argument("--password-file", type=Path)
    args = parser.parse_args()
    u = urlsplit(args.url)
    if u.path not in ("", "/") or u.query or u.fragment or u.username or u.password:
        parser.error("Use the tracker origin without a path, query, or credentials")
    base = f"{u.scheme}://{u.netloc}/"
    headers = {}
    if args.password_file:
        if u.scheme != "https":
            parser.error("Send the demo login only over verified HTTPS")
        secret = args.password_file.read_text().strip()
        headers["Authorization"] = "Basic " + base64.b64encode(("demo:" + secret).encode()).decode()
    elif u.scheme != "http" or u.hostname != "127.0.0.1":
        parser.error("An unauthenticated seed must target the loopback tracker")
    opener = build_opener(SameOriginRedirect)

    def read(incident):
        with opener.open(Request(base + "?id=" + incident, headers=headers), timeout=8) as r:
            return r.read().decode()

    def form(incident, fields):
        nonce = re.search(r'name="nonce" value="([^"]+)"', read(incident))[1]
        body = urlencode({"nonce": nonce, "id": incident, **fields}).encode()
        with opener.open(Request(base, data=body, headers=headers), timeout=8) as r:
            return urlsplit(r.url).query.removeprefix("id="), r.read().decode()

    for incident, (owner, status, note) in SCENARIOS.items():
        page = read(incident)
        if html.escape(note) in page:
            print(incident, "already seeded")
            continue
        selected = re.search(r'<select id="status"[^>]*>(.*?)</select>', page, re.S)[1]
        timeline = [html.unescape(line) for line in re.findall(r'<li>(.*?) <span class="small">', page)]
        if ('name="owner" value="Unassigned"' not in page or '<option selected>Open</option>' not in selected
                or len(timeline) != 1 or not timeline[0].startswith("Imported synthetic alert for ")):
            print(incident, "skipped: already has demo activity")
            continue
        _, after = form(incident, {"action": "update", "status": status, "owner": owner, "note": note})
        assert f"SEV-2 · {status}" in after and html.escape(note) in after
        print(incident, status)

    ids = re.findall(r'href="/\?id=(INC-[0-9]+)"', read("INC-004"))
    titles = {html.unescape(re.findall(r'<h2>(.*?)</h2>', read(i))[1]): i for i in ids}
    for title, service, severity in INTAKE:
        if title in titles:
            print(titles[title], "already present")
            continue
        incident, after = form("INC-004", {"action": "create", "title": title, "service": service, "severity": severity})
        assert re.fullmatch(r"INC-[0-9]+", incident) and html.escape(title) in after
        assert f"{severity} · Open" in after and "No source evidence attached." in after
        print(incident, severity, title)

    queue = read("INC-004")
    print("Queue verified:", " ".join(re.findall(r'href="/\?id=(INC-[0-9]+)"', queue)))
    assert "Inventory error rate spiking" in queue and "INC-004-CHANGE" in queue


if __name__ == "__main__":
    main()
