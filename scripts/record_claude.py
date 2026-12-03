"""Record live Claude runs (needs ANTHROPIC_API_KEY):
  intake     3 runs over the 5 plan documents  -> runs/claude/intake_run{k}.json
  concierge  3 runs over the 30 member questions -> runs/claude/concierge_run{k}.jsonl
"""
from __future__ import annotations
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import anthropic, yaml  # noqa: E402
from onboard.claude_extract import extract  # noqa: E402
from concierge.answer import claude as answer  # noqa: E402

OUT = ROOT / "runs" / "claude"


def retry(fn, *a):
    err = ""
    for _ in range(3):
        try:
            return fn(*a), ""
        except Exception as exc:
            err = f"{type(exc).__name__}: {exc}"
    return None, err


def intake(client, k):
    plans = list(yaml.safe_load((ROOT / "data/gold_facts.yml").read_text()))
    def one(p):
        r, err = retry(extract, (ROOT / f"data/sbc_text/{p}.txt").read_text(), client)
        facts, usage = r if r else ({}, {"cost_usd": 0, "latency_s": 0})
        return p, {"facts": facts, "usage": usage, **({"error": err} if err else {})}
    with ThreadPoolExecutor(max_workers=5) as pool:
        res = dict(pool.map(one, plans))
    (OUT / f"intake_run{k}.json").write_text(json.dumps(res, indent=1))
    print(f"intake run {k}: ${sum(v['usage']['cost_usd'] for v in res.values()):.3f}, errors {sum('error' in v for v in res.values())}")


def concierge(client, k):
    cases = [json.loads(l) for l in (ROOT / "data/concierge_cases.jsonl").read_text().splitlines()]
    def one(c):
        r, err = retry(answer, c["input"]["question"], c["input"]["facts"], client)
        proposed, usage = r if r else ({"action": "handoff", "keys": [], "answer": "", "reason": "not_in_plan_documents"}, {"cost_usd": 0, "latency_s": 0})
        return {"id": c["id"], "question": c["input"]["question"], "proposed": proposed, "usage": usage, **({"error": err} if err else {})}
    with ThreadPoolExecutor(max_workers=6) as pool:
        res = list(pool.map(one, cases))
    (OUT / f"concierge_run{k}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in res))
    print(f"concierge run {k}: ${sum(x['usage']['cost_usd'] for x in res):.3f}, errors {sum('error' in x for x in res)}")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    client = anthropic.Anthropic()
    for k in (1, 2, 3):
        intake(client, k)
        concierge(client, k)
