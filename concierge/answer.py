"""The concierge. It answers a member's question only from that member's loaded plan facts and names the fact it used.

Two setups share the same guardrails (concierge.guard):
  keyword_lookup  maps words in the question to a fact (no model)
  claude          Claude picks the fact(s) and writes a plain answer, or hands off
"""
from __future__ import annotations
import json, os, re, time
from onboard.fields import FIELDS

MODEL = os.environ.get("CONCIERGE_MODEL", "claude-opus-5-5")
PRICE_IN, PRICE_OUT = 4.0 / 1e6, 20.0 / 1e6

KEYWORDS = [
    (r"out.of.network.*(deductible)|deductible.*out.of.network", "deductible_{who}_out"),
    (r"out.of.network.*(max|out.of.pocket|most)|(max|most).*out.of.network", "oop_max_{who}_out"),
    (r"deductible", "deductible_{who}_in"),
    (r"out.of.pocket|maximum|most I|cap", "oop_max_{who}_in"),
    (r"specialist|dermatolog|cardiolog", "specialist_visit_in"),
    (r"urgent care", "urgent_care_in"),
    (r"emergency|\bER\b", "er_facility_in"),
    (r"generic|prescription|drug", "generic_drugs_in"),
    (r"preventive|physical|annual|check.?up|screening|vaccine|flu shot", "preventive_in"),
    (r"primary care|doctor|PCP|sick visit", "pcp_visit_in"),
]


def keyword_lookup(question: str, facts: dict) -> dict:
    who = "family" if re.search(r"\bfamily|kids|spouse|wife|husband\b", question, re.I) else "individual"
    for pat, key in KEYWORDS:
        if re.search(pat, question, re.I):
            k = key.format(who=who)
            if k in facts:
                return {"action": "answer", "keys": [k], "answer": f"{FIELDS[k]}: {facts[k]['value']}."}
    return {"action": "handoff", "reason": "not_in_plan_documents", "keys": [], "answer": ""}


SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["action", "keys", "answer", "reason"],
    "properties": {
        "action": {"type": "string", "enum": ["answer", "handoff"]},
        "keys": {"type": "array", "items": {"type": "string", "enum": list(FIELDS)}},
        "answer": {"type": "string"},
        "reason": {"type": "string", "enum": ["none", "claim_or_bill", "appeal", "eligibility_change", "medical_advice", "not_in_plan_documents"]},
    },
}

SYSTEM = """You are the benefits concierge for one employee. You get the plan facts loaded for their plan (from its Summary of Benefits and Coverage) and their question.

Answer only from those plan facts. Put the keys of every fact you used in keys. Write the answer in one or two plain sentences, quoting the dollar amounts or percentages exactly as the facts give them.

Hand off to a human (action handoff, answer empty, keys empty) when the question is about a specific claim or bill, an appeal, adding or dropping people or other eligibility changes, asks for medical advice, or cannot be answered from the facts given (for example a specific procedure, drug or provider the facts do not cover). Set reason accordingly; use reason none when you answer."""


def claude(question: str, facts: dict, client=None) -> tuple[dict, dict]:
    import anthropic
    client = client or anthropic.Anthropic()
    payload = {"plan_facts": {k: {"meaning": FIELDS[k], "value": v["value"]} for k, v in facts.items()}, "question": question}
    t0 = time.time()
    msg = client.beta.messages.create(
        model=MODEL, max_tokens=8000, system=SYSTEM,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": json.dumps(payload, indent=1)}],
    )
    if msg.stop_reason == "refusal":
        raise RuntimeError("model declined the request")
    out = json.loads(next(b.text for b in msg.content if b.type == "text"))
    cost = msg.usage.input_tokens * PRICE_IN + msg.usage.output_tokens * PRICE_OUT
    return out, {"model": msg.model, "latency_s": round(time.time() - t0, 2), "cost_usd": round(cost, 5)}
