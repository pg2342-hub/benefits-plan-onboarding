"""Form 5500 savings scan: where one employer's insured health plan sits against peers, from public filings only.

Reads data/f5500/health_insured_<year>.csv (built by scripts/fetch_sources.py from the DOL Form 5500 and
Schedule A datasets) and writes runs/savings_scan.json.

Peers: 2024 plan years, same state, 0.5x to 2x the target's participants, and sane rows only
(premium per participant between $3,000 and $30,000, broker commissions under 15% of premium).

What a filing can and cannot show: premiums and broker pay on the insured health contracts, and participants
at the start of the year. It does not show plan design, who is covered (employee vs family mix), or claims for
fully insured small groups, so a high cost per participant is a question to ask, not proof of overpaying.
"""
import csv, json, statistics as st, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = {"year": 2024, "target_ein": "271457904"}  # set by --ein


def f(x, k):
    try:
        return float(x[k] or 0)
    except ValueError:
        return 0.0


def sane(x):
    n, p = f(x, "participants_boy"), f(x, "premium")
    return n >= 50 and p > 0 and 3000 <= p / n <= 30000 and f(x, "broker_comm") / p < 0.15


def pct_rank(v, xs):
    return round(100 * sum(1 for x in xs if x < v) / len(xs))


def scan(ein, rows):
    mine = [x for x in rows if x["ein"] == ein and x["plan_year_begin"].startswith(str(CFG["year"]))]
    if not mine:
        raise SystemExit(f"no {CFG['year']} insured health filing for EIN {ein}")
    t = max(mine, key=lambda x: f(x, "premium"))
    n, prem = f(t, "participants_boy"), f(t, "premium")
    comm, fees = f(t, "broker_comm"), f(t, "broker_fees")
    peers = [x for x in rows if x["ein"] != ein and x["state"] == t["state"] and sane(x)
             and x["plan_year_begin"].startswith(str(CFG["year"])) and 0.5 * n <= f(x, "participants_boy") <= 2 * n]
    ppp = [f(x, "premium") / f(x, "participants_boy") for x in peers]
    cpct = [100 * f(x, "broker_comm") / f(x, "premium") for x in peers]
    paid_comm = [c for c in cpct if c > 0]
    bpct = [100 * (f(x, "broker_comm") + f(x, "broker_fees")) / f(x, "premium") for x in peers]
    me_b = 100 * (comm + fees) / prem
    me_ppp, me_c = prem / n, 100 * comm / prem
    med = st.median(ppp)
    return {
        "year": CFG["year"], "sponsor": t["sponsor"], "plan_name": t["plan_name"], "state": t["state"],
        "ack_id": t["ack_id"], "carriers": t["carriers"], "participants": int(n),
        "premium": round(prem), "premium_per_participant": round(me_ppp),
        "broker_commissions": round(comm), "broker_fees": round(fees), "commission_pct": round(me_c, 2),
        "peers": {"count": len(peers), "rule": f"{t['state']}, {CFG['year']} plan year, {int(0.5*n)} to {int(2*n)} participants",
                  "median_premium_per_participant": round(med),
                  "p25_premium_per_participant": round(st.quantiles(ppp, n=4)[0]),
                  "p75_premium_per_participant": round(st.quantiles(ppp, n=4)[2]),
                  "median_commission_pct_where_paid": round(st.median(paid_comm), 2),
                  "share_paying_commission": round(100 * len(paid_comm) / len(peers)),
                  "median_broker_pay_pct": round(st.median(bpct), 2),
                  "share_paying_broker_fees": round(100 * sum(1 for x in peers if f(x, "broker_fees") > 0) / len(peers))},
        "target_rank_premium_per_participant": pct_rank(me_ppp, ppp),
        "target_rank_commission_pct": pct_rank(me_c, cpct),
        "broker_pay_pct": round(me_b, 2),
        "target_rank_broker_pay_pct": pct_rank(me_b, bpct),
        "gap_to_peer_median_total": round(max(0, (me_ppp - med) * n)),
        "histogram": [round(x) for x in ppp],
    }


if __name__ == "__main__":
    if "--ein" in sys.argv:
        CFG["target_ein"] = sys.argv[sys.argv.index("--ein") + 1]
    rows = list(csv.DictReader(open(ROOT / f"data/f5500/health_insured_{CFG['year']}.csv", encoding="utf-8")))
    out = scan(CFG["target_ein"], rows)
    (ROOT / "runs").mkdir(exist_ok=True)
    (ROOT / "runs/savings_scan.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "histogram"}, indent=1))
