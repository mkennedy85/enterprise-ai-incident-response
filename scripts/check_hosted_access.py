"""Probe the pinned hosted model once; never print keys, bodies, or headers."""
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

URL = "https://api.openai.com/v1/responses"
CODES = {
    "api_key_spend_limit_exceeded", "billing_hard_limit_reached",
    "credit_balance_exhausted", "insufficient_quota", "invalid_api_key",
    "model_not_found", "organization_spend_limit_exceeded",
    "organization_usage_limit_exceeded", "project_spend_limit_exceeded",
    "rate_limit_exceeded", "slow_down", "usage_limit_exceeded",
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def known_error_code(response):
    try:
        code = json.loads(response.read(8192))["error"]["code"]
    except (LookupError, ValueError, TypeError, OSError):
        return "unclassified"
    return code if isinstance(code, str) and code in CODES else "unclassified"


def check(model, key, opener=None):
    if not key.strip():
        return False, "OPENAI_API_KEY is not configured; no request made."
    if opener is None:
        opener = build_opener(NoRedirect())
    request = Request(
        URL, method="POST",
        headers={"Authorization": "Bearer " + key.strip(), "Content-Type": "application/json"},
        data=json.dumps({"model": model, "input": "Reply OK.", "max_output_tokens": 16,
                         "reasoning": {"effort": "none"}, "store": False}).encode(),
    )
    try:
        with opener.open(request, timeout=20):
            return True, "Hosted model request accepted; proceeding to the unchanged comparison."
    except HTTPError as response:
        with response:
            return False, f"Hosted model probe failed: HTTP {response.code}; code={known_error_code(response)}."
    except (URLError, TimeoutError, OSError):
        return False, "Hosted model probe could not reach the provider; no comparison run."


if __name__ == "__main__":
    manifest = Path(__file__).resolve().parents[1] / "manifest.json"
    model = json.loads(manifest.read_text())["model"]
    ok, message = check(model, os.getenv("OPENAI_API_KEY", ""))
    print(message, flush=True)
    raise SystemExit(0 if ok else 1)
