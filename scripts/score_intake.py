"""Score plan intake against the hand labels in data/gold_facts.yml.

For each setup and plan: facts loaded right, loaded wrong (a wrong number would reach employees: critical),
and left for a human (missing or dropped by the validator). Writes runs/intake_summary.json.

Setups: rules (fixed patterns, no model) and claude (recorded live runs in runs/claude/intake_run{k}.json).
Both go through onboard.validate.
"""
import json, re, sys, pathlib, yaml
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from onboard import rules
from onboard.validate import validate

GOLD = yaml.safe_load((ROOT / "data/gold_facts.yml").read_text())
# Figures that may appear next to the accepted one because the SBC states them together for the same service.
ALSO_OK = {"plan_b": {"er_facility_in": ["20%"]}, "plan_c": {"er_facility_in": ["30%"]},
           "plan_d": {"generic_drugs_in": []}}


def matches(value: str, accepted: list[str], extra: list[str] = ()) -> bool:
    """Right when the value states an accepted figure and no other figure (a value that mixes in the
    out-of-network column, say, would show an employee two numbers)."""
    v = " ".join((value or "").lower().split())
    acc = [a.lower() for a in accepted]
    if not any(re.search(re.escape(a) + r"(?![\d,])", v) for a in acc):
        return False
    figures = re.findall(r"\$[\d,]+(?:\.\d\d)?|\d+%", v)
    ok = set(acc) | {e.lower() for e in extra}
    return all(f in ok for f in figures)


def score(loaded_by_plan: dict) -> dict:
    out = {"plans": {}, "right": 0, "wrong": 0, "to_human": 0, "total": 0}
    for pid, gold in GOLD.items():
        res = loaded_by_plan[pid]
        rows = []
        for k, acc in gold.items():
            f = res["facts"].get(k)
            extra = ALSO_OK.get(pid, {}).get(k, [])
            state = "to_human" if not f else ("right" if matches(f["value"], acc, extra) else "wrong")
            rows.append({"key": k, "state": state, "value": f["value"] if f else None, "accepted": acc})
            out[state] += 1; out["total"] += 1
        out["plans"][pid] = {"rows": rows, "issues": res["issues"], "dropped": res["dropped"], "status": res["status"]}
    return out


def run_rules():
    return {p: validate(t := (ROOT / f"data/sbc_text/{p}.txt").read_text(), rules.extract(t)) for p in GOLD}


def run_claude(k):
    path = ROOT / f"runs/claude/intake_run{k}.json"
    if not path.exists():
        return None
    rec = json.loads(path.read_text())
    return {p: {**validate((ROOT / f"data/sbc_text/{p}.txt").read_text(), rec[p]["facts"]), "usage": rec[p]["usage"]} for p in GOLD}


if __name__ == "__main__":
    summary = {"rules": score(run_rules())}
    for k in (1, 2, 3):
        r = run_claude(k)
        if r:
            s = score(r)
            s["cost_usd"] = round(sum(x["usage"]["cost_usd"] for x in r.values()), 4)
            s["latency_s"] = round(sum(x["usage"]["latency_s"] for x in r.values()) / len(r), 1)
            summary[f"claude_run{k}"] = s
    (ROOT / "runs/intake_summary.json").write_text(json.dumps(summary, indent=1))
    for name, s in summary.items():
        print(f"{name}: {s['right']} right, {s['wrong']} wrong, {s['to_human']} left for a human, of {s['total']}")
