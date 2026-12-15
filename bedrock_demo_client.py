"""Optional private bridge client: caller handles SQLite budget reservation."""
import json
import os
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class DenyRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def enabled():
    return bool(os.getenv("BEDROCK_DEMO_URL") and os.getenv("BEDROCK_DEMO_SECRET"))


def investigate(incident):
    target = os.environ["BEDROCK_DEMO_URL"]
    parsed = urlsplit(target)
    if (parsed.scheme != "https" or parsed.port is not None or parsed.username
            or parsed.password or not (parsed.hostname or "").endswith(".execute-api.us-west-2.amazonaws.com")):
        raise ValueError("Invalid private demonstration bridge")
    request = Request(target, data=json.dumps({"id": incident}).encode(),
                      headers={"Content-Type": "application/json",
                               "X-Demo-Investigation-Key": os.environ["BEDROCK_DEMO_SECRET"]})
    with build_opener(DenyRedirect).open(request, timeout=14) as reply:
        data = json.loads(reply.read(16000))
    if data.get("status") not in {"ok", "unknown", "refused"} or not isinstance(data.get("text"), str):
        raise ValueError("No supported model response")
    return data
