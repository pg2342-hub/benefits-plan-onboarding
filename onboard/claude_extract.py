"""The model step for intake: Claude reads one SBC and returns each plan fact with the exact words it came from.
It only reads. onboard.validate keeps a fact only when its quote is really in the SBC and the numbers hang together.
"""
from __future__ import annotations
import json, os, time
from .fields import FIELDS

MODEL = os.environ.get("ONBOARD_MODEL", "claude-opus-5-5")
PRICE_IN, PRICE_OUT = 4.0 / 1e6, 20.0 / 1e6

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["facts"],
    "properties": {"facts": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["key", "value", "quote"],
        "properties": {
            "key": {"type": "string", "enum": list(FIELDS)},
            "value": {"type": "string", "description": "Short value as the SBC states it, e.g. '$1,500', '$25 copay', '20% coinsurance', 'No charge', 'Not covered', 'Not applicable'"},
            "quote": {"type": "string", "description": "Exact words copied from the SBC text that state this value (one line or cell, verbatim)"},
        }}}},
}

SYSTEM = "You onboard a new employer's health plan for a benefits team. You get the text of one Summary of Benefits and Coverage (SBC), extracted from PDF so table columns may be run together on one line.\n\nReturn every fact below that the SBC states. Facts:\n" + "\n".join(f"- {k}: {v}" for k, v in FIELDS.items()) + """

Rules:
- 'in' means the plan's in-network (or preferred / tier 1 network) column; 'out' means out-of-network. If the plan has more than one in-network tier, use the lowest-cost in-network tier and say so in nothing; just use it.
- For cost share, give what the member pays for the visit or service itself, e.g. '$30 copay', '20% coinsurance', 'No charge', '$30 copay; deductible does not apply' is fine to shorten to '$30 copay'.
- If the plan has no out-of-network coverage, use 'Not covered' for out-of-network facts. If the SBC does not state a fact, leave it out. Never guess.
- quote must be copied character for character from the SBC text, short, and contain the value."""


def extract(text: str, client=None) -> tuple[dict, dict]:
    import anthropic
    client = client or anthropic.Anthropic()
    t0 = time.time()
    msg = client.beta.messages.create(
        model=MODEL, max_tokens=16000, system=SYSTEM,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": text}],
    )
    if msg.stop_reason == "refusal":
        raise RuntimeError("model declined the request")
    out = json.loads(next(b.text for b in msg.content if b.type == "text"))
    facts = {f["key"]: {"value": f["value"], "quote": f["quote"]} for f in out["facts"]}
    cost = msg.usage.input_tokens * PRICE_IN + msg.usage.output_tokens * PRICE_OUT
    return facts, {"model": msg.model, "latency_s": round(time.time() - t0, 2), "cost_usd": round(cost, 5),
                   "input_tokens": msg.usage.input_tokens, "output_tokens": msg.usage.output_tokens}
