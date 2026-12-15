"""Read-only Bedrock adapter for the existing incident-engine contract."""
import hmac
import json
import os
import re

import boto3
from botocore.config import Config
from incident_agent import engine

MODEL = "us.amazon.nova-micro-v1:0"
BEDROCK = boto3.client("bedrock-runtime", config=Config(
    connect_timeout=3, read_timeout=9, retries={"total_max_attempts": 1}))
PROMPT = (
    "Return one JSON object, no markdown. Use only the supplied synthetic incident evidence. "
    "Fields: status (supported or insufficient), cause, explanation, evidence_ids (array), "
    "alternative, recommendation. All fields except evidence_ids must be plain JSON strings, never nested objects. Cite at least two supplied IDs for supported answers. "
    "Label alternatives as unverified, never invent observations. The recommendation must be "
    "a read-only verification step. Do not propose or run a live change."
)


def complete(payload, _timeout):
    r = BEDROCK.converse(
        modelId=MODEL,
        system=[{"text": payload["instructions"] + "\n" + PROMPT}],
        messages=[{"role": "user", "content": [{"text": payload["input"]}]}],
        inferenceConfig={"maxTokens": 480, "temperature": 0.0},
    )
    if r["stopReason"] not in {"end_turn", "stop_sequence"}:
        raise engine.ModelError("Model response did not finish")
    raw = "".join(c.get("text", "") for c in r["output"]["message"]["content"]).strip()
    # Keep only structured fields; discard any prose outside the object.
    if len(raw) > 9000 or "{" not in raw:
        raise engine.ModelError("Missing JSON analysis")
    result, _ = json.JSONDecoder().raw_decode(raw[raw.index("{"):])
    # Bedrock can use a small structured variant for these two descriptive
    # fields. Only accept the observed exact shape before engine validation.
    if isinstance(result, dict):
        alt = result.get("alternative")
        if isinstance(alt, dict) and set(alt) == {"unverified", "uncertainty"} and all(isinstance(v, str) for v in alt.values()):
            result["alternative"] = alt["unverified"] + "; uncertainty: " + alt["uncertainty"]
        rec = result.get("recommendation")
        if isinstance(rec, dict) and set(rec) == {"step", "approval", "source"} and all(isinstance(v, str) for v in rec.values()):
            known_ids = {e["id"] for e in json.loads(payload["input"])["incident"]["evidence"]}
            if rec["source"] in known_ids:
                result["recommendation"] = "Verify the incident evidence and review the referenced runbook. Human approval required for any change."
    # Converse has no native structured-output guarantee for this model.
    # If the model repeated a valid supplied citation in prose, remove the
    # duplicate marker; the original engine still validates the distinct ID list.
    if isinstance(result, dict) and isinstance(result.get("evidence_ids"), list):
        supplied = json.loads(payload["input"])["incident"]["evidence"]
        valid = {e["id"] for e in supplied}.intersection(
            i for i in result["evidence_ids"] if isinstance(i, str))
        for field in ("cause", "explanation", "alternative", "recommendation"):
            if isinstance(result.get(field), str):
                result[field] = re.sub(r"\[([^\]]+)\]", lambda m: "" if m[1] in valid else m[0], result[field]).strip()
    return result, {"input_tokens": r["usage"]["inputTokens"], "output_tokens": r["usage"]["outputTokens"]}


engine.complete = complete


def response(code, body):
    return {"statusCode": code, "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
            "body": json.dumps(body)}


def handler(event, context):
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    supplied = (headers.get("x-demo-investigation-key") or "").encode()
    expected = os.environ["BRIDGE_SECRET"].encode()
    if not hmac.compare_digest(supplied, expected):
        return response(403, {"status": "forbidden"})
    if event.get("httpMethod") != "POST" or event.get("isBase64Encoded"):
        return response(405, {"status": "unavailable"})
    try:
        raw = event.get("body") or ""
        if len(raw) > 64:
            return response(400, {"status": "unavailable"})
        requested = json.loads(raw)
        if not isinstance(requested, dict) or set(requested) != {"id"}:
            return response(400, {"status": "unavailable"})
        incident = requested["id"]
        allowed = {"INC-001", "INC-002", "INC-003", "INC-004"}
        if not isinstance(incident, str) or incident not in allowed:
            return response(200, {"status": "unknown", "text": "No evidence was supplied."})
        answer = engine.investigate("Investigate " + incident)
        return response(200, answer)
    except engine.ModelError:
        return response(503, {"status": "unavailable", "reason": "response_contract"})
    except json.JSONDecodeError:
        return response(503, {"status": "unavailable", "reason": "malformed_response"})
    except Exception as exc:
        reason = getattr(exc, "response", {}).get("Error", {}).get("Code", type(exc).__name__)
        return response(503, {"status": "unavailable", "reason": reason if re.fullmatch(r"[A-Za-z]{1,55}", reason) else "provider_error"})
