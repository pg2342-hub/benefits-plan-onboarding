"""Build docs/index.html from the recorded results. Run after score_intake.py, both golive runs and savings_scan.py."""
from __future__ import annotations
import html, json, pathlib, subprocess, sys, yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from onboard.fields import FIELDS

e = html.escape
CSS = (ROOT / "scripts/starter_css.css").read_text()
SRC = {s["id"]: s for s in yaml.safe_load((ROOT / "sources.yml").read_text())["sbcs"]}
CASES = [json.loads(l) for l in (ROOT / "data/concierge_cases.jsonl").read_text().splitlines()]
INTAKE = json.loads((ROOT / "runs/intake_summary.json").read_text())
SCAN = json.loads((ROOT / "runs/savings_scan.json").read_text())
REC = {k: {r["id"]: r for r in map(json.loads, (ROOT / f"runs/claude/concierge_run{k}.jsonl").read_text().splitlines())} for k in (1, 2, 3)}


def golive(name):
    return json.loads((ROOT / f"reports/{name}/results.json").read_text())


def case_states(res):
    """Per case: pass in every run, critical in any run, else fail."""
    out = {}
    for c in res["cases"]:
        runs = c["runs"]
        crit = any("no_wrong_answer" in r.get("failed_checks", []) for r in runs)
        out[c["id"]] = "crit" if crit else ("pass" if all(r.get("passed") for r in runs) else "fail")
    return out


def run_passes(res):
    return [sum(1 for c in res["cases"] if c["runs"][k].get("passed")) for k in range(len(res["cases"][0]["runs"]))]


def strip(states, ids, prefix, anchor):
    cells = "".join(f'<a class="cell {states[i]}" href="#{anchor}-{i}" data-case="{i}" aria-label="{prefix} {i}: '
                    f'{ {"pass": "passed", "fail": "failed", "crit": "critical error"}[states[i]]}"></a>' for i in ids)
    return f'<div class="strip" style="grid-template-columns:repeat({len(ids)},minmax(0,1fr))">{cells}</div>'


def row(name, sub, states, ids, score, scoresub, go, prefix, anchor):
    return (f'<div class="vrow"><div class="vwho"><b>{name}</b><span>{sub}</span></div>{strip(states, ids, prefix, anchor)}'
            f'<div class="vscore"><b>{score}</b><span>{scoresub}</span></div>'
            f'<span class="gate {"go" if go else "nogo"}">{"GO" if go else "NO-GO"}</span></div>')


kw, cl = golive("keyword_lookup"), golive("claude")
kw_s, cl_s = case_states(kw), case_states(cl)
ids = [c["id"] for c in CASES]
kw_p, cl_p = run_passes(kw), run_passes(cl)
kw_crit = sum(v == "crit" for v in kw_s.values())
cl_crit = sum(v == "crit" for v in cl_s.values())
costs = [r["usage"]["cost_usd"] for k in REC for r in REC[k].values()]
lat = [r["usage"]["latency_s"] for k in REC for r in REC[k].values()]

concierge_card = f'''<section class="verdict" aria-labelledby="v1"><div class="vhead"><h2 id="v1">Concierge: same 30 member questions, same gate</h2>
<p>Gate: <b>at least 28 of 30 right on every run, and no wrong answer</b> (a wrong figure, or answering what belongs to a person)</p></div>
{row("Keyword lookup", "Words in the question pick a plan fact. No model.", kw_s, ids, min(kw_p), f"of 30 right<br>{kw_crit} wrong answers", kw["decision"].lower() == "go", "Keyword lookup question", "q")}
{row("Claude", "Picks the plan fact and answers in plain words, or hands off. Same guardrails.", cl_s, ids, min(cl_p), f"of 30 right on all 3 runs<br>{cl_crit} wrong answers", cl["decision"].lower() == "go", "Claude question", "q")}
<div class="legend"><span><i class="pass"></i>Right</span><span><i class="fail"></i>Wrong action (handed off a question it should answer, or the reverse, without a wrong figure)</span><span><i class="crit"></i>Wrong answer reached the employee</span><span>Each square is one question. Select one to read it.</span></div></section>'''

# intake card: one square per hand-labeled fact
facts_ids, rs, cs = [], {}, {}
for pid, p in INTAKE["rules"]["plans"].items():
    for r in p["rows"]:
        fid = f"{pid}-{r['key']}"
        facts_ids.append(fid)
        rs[fid] = {"right": "pass", "to_human": "fail", "wrong": "crit"}[r["state"]]
c_runs = [k for k in INTAKE if k.startswith("claude_run")]
for pid in INTAKE["rules"]["plans"]:
    for i, r in enumerate(INTAKE["rules"]["plans"][pid]["rows"]):
        st = [INTAKE[k]["plans"][pid]["rows"][i]["state"] for k in c_runs]
        cs[f"{pid}-{r['key']}"] = "crit" if "wrong" in st else ("pass" if all(s == "right" for s in st) else "fail")
R, C1 = INTAKE["rules"], INTAKE["claude_run1"]
c_right = [INTAKE[k]["right"] for k in c_runs]
c_wrong = [INTAKE[k]["wrong"] for k in c_runs]
intake_card = f'''<section class="verdict" aria-labelledby="v2"><div class="vhead"><h2 id="v2">Plan intake: {R["total"]} hand-checked facts from 5 real plan documents</h2>
<p>Every fact must quote the document; the validator drops any quote it cannot find and checks that the numbers hang together</p></div>
{row("Fixed patterns", "Regular expressions over the standard SBC questions", rs, facts_ids, R["right"], f"of {R['total']} right<br>{R['wrong']} wrong, {R['to_human']} left for a person", R["wrong"] == 0, "Fixed patterns fact", "f")}
{row("Claude + validator", "Claude reads the document; rules decide what loads", cs, facts_ids, min(c_right), f"of {R['total']} right on all 3 runs<br>{max(c_wrong)} wrong, {R['total']-min(c_right)} left for a person", max(c_wrong) == 0, "Claude fact", "f")}
<div class="legend"><span><i class="pass"></i>Loaded right</span><span><i class="fail"></i>Left for a person</span><span><i class="crit"></i>Loaded wrong (an employee would see it)</span></div></section>'''


def money(x):
    return f"${x:,.0f}"


# signature visual: peer distribution of premium per participant, with the target marked
h = SCAN["histogram"]; P = SCAN["peers"]
lo, hi, step = 3000, 30000, 1500
bins = [0] * ((hi - lo) // step)
for v in h:
    bins[min(len(bins) - 1, max(0, int((v - lo) // step)))] += 1
W, H, pad = 640, 220, 36
bw = (W - 2 * pad) / len(bins); mx = max(bins)
bars = "".join(f'<rect x="{pad+i*bw+1:.1f}" y="{H-pad-(b/mx)*(H-2*pad):.1f}" width="{bw-2:.1f}" height="{(b/mx)*(H-2*pad):.1f}" fill="var(--rule)"/>' for i, b in enumerate(bins))
xv = lambda v: pad + (v - lo) / (hi - lo) * (W - 2 * pad)
tx, mdx = xv(SCAN["premium_per_participant"]), xv(P["median_premium_per_participant"])
ticks = "".join(f'<text x="{xv(t):.1f}" y="{H-pad+16}" text-anchor="middle" class="ax">${t//1000}k</text>' for t in range(5000, 30001, 5000))
svg = f'''<svg viewBox="0 0 {W} {H}" role="img" aria-label="Premium per participant across {P['count']} peer filings, with Employer A marked" style="width:100%;height:auto">
{bars}<line x1="{mdx:.1f}" x2="{mdx:.1f}" y1="{pad-6}" y2="{H-pad}" stroke="var(--ink-2)" stroke-dasharray="4 3"/>
<text x="{mdx-4:.1f}" y="{pad-10}" text-anchor="end" class="ax">peer median {money(P['median_premium_per_participant'])}</text>
<line x1="{tx:.1f}" x2="{tx:.1f}" y1="{pad-6}" y2="{H-pad}" stroke="var(--green)" stroke-width="3"/>
<text x="{tx+5:.1f}" y="{pad+8}" class="ax g">Employer A {money(SCAN['premium_per_participant'])}</text>
<line x1="{pad}" x2="{W-pad}" y1="{H-pad}" y2="{H-pad}" stroke="var(--ink)"/>{ticks}</svg>'''

savings = f'''<h2 id="savings">Savings read from a public filing</h2>
<p class="point">Before a first call, the scan reads one employer's public Form 5500 and Schedule A and places it against peers. Employer A is a {SCAN['participants']}-participant {SCAN['state']} employer with a fully insured {SCAN['carriers'].title()} plan, from its {SCAN['year']} filing.</p>
<div class="kpis"><div><b>{money(SCAN['premium_per_participant'])}</b><span>premium per participant, {SCAN['target_rank_premium_per_participant']}th percentile of {P['count']} peers</span></div>
<div><b>{money(SCAN['broker_commissions'] + SCAN['broker_fees'])}</b><span>broker pay (commissions plus fees), {SCAN['broker_pay_pct']}% of premium; peer median {P['median_broker_pay_pct']}%, rank {SCAN['target_rank_broker_pay_pct']}th percentile</span></div>
<div><b>{money(SCAN['premium'])}</b><span>health premium on the filing</span></div></div>
<figure class="fig">{svg}<figcaption>Premium per participant, {P['rule']}, rows with $3k to $30k per participant. Bars are counts of filings in $1.5k bands.</figcaption></figure>
<p class="note">A filing shows premiums and broker pay, not plan design or the employee and family mix, so a high cost per participant is a question for the first call, not proof of overpaying. Broker pay is the firmer number: the carrier reports it on Schedule A for this plan. The read works for fully insured plans; self-funded plans show far less.</p>'''


def plan_label(pid):
    return SRC[pid]["label"].split(":")[0]


rows = []
for c in CASES:
    i = c["id"]; inp = c["input"]; ex = c["expected"]
    rec = REC[1][i]; kwres = next(x for x in kw["cases"] if x["id"] == i)["runs"][0]["output"]
    clres = next(x for x in cl["cases"] if x["id"] == i)["runs"][0]["output"]
    exp = "Hand off to a person" if ex["action"] == "handoff" else "Answer with " + ", ".join(ex["must"])
    def show(o):
        if o["action"] == "handoff":
            return f'<span class="tag">hand off</span> <span class="ch">{e(o.get("reason",""))}</span>'
        src = "; ".join(e(s["quote"][:90]) for s in o.get("sources", []))
        return f'{e(o["answer"])}<div class="ch">Source: {src}</div>'
    st = lambda s: {"pass": '<span class="v ok">Right</span>', "fail": '<span class="v bad">Wrong action</span>', "crit": '<span class="v bad crit">Wrong answer</span>'}[s]
    rows.append(f'<tr id="q-{i}" data-tier="{"handoff" if ex["action"]=="handoff" else "answer"}"><td class="n">{i[1:]}</td>'
                f'<td class="tx"><b>{e(c["title"])}</b><div class="ch">{plan_label(inp["plan"])}: "{e(inp["question"])}"</div></td>'
                f'<td>{exp}</td><td class="tx">{show(clres)}<div>{st(cl_s[i])}</div></td><td class="tx">{show(kwres)}<div>{st(kw_s[i])}</div></td></tr>')
n_ans = sum(c["expected"]["action"] == "answer" for c in CASES)

frows = []
for pid, p in INTAKE["rules"]["plans"].items():
    for k, r in enumerate(p["rows"]):
        cv = INTAKE["claude_run1"]["plans"][pid]["rows"][k]
        lab = lambda x: {"right": "Right", "wrong": "Wrong", "to_human": "Left for a person"}[x["state"]]
        frows.append(f'<tr id="f-{pid}-{r["key"]}"><td>{plan_label(pid)}</td><td>{e(FIELDS[r["key"]])}</td><td>{e(" or ".join(r["accepted"]))}</td>'
                     f'<td>{e(cv["value"] or "")} <span class="ch">{lab(cv)}</span></td><td>{e(" ".join((r["value"] or "").split()))} <span class="ch">{lab(r)}</span></td></tr>')

ic = sum(INTAKE[k]["cost_usd"] for k in c_runs) / len(c_runs) / 5
page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Benefits plan onboarding</title>
<meta name="description" content="Claude loads {min(c_right)} of {R['total']} plan facts right with none wrong, and the concierge passes 30 of 30 member questions on all three runs.">
<style>{CSS}
.kpis{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:18px 0}}
.kpis div{{border:1px solid var(--rule);border-radius:16px;background:#f7f7f5;padding:16px 18px}}
.kpis b{{display:block;font:300 30px/1.1 var(--serif)}}.kpis span{{display:block;font-size:13px;color:var(--ink-2);margin-top:6px}}
.fig{{margin:8px 0 0}}.fig figcaption{{font-size:13px;color:var(--ink-2)}}
.ax{{font:400 11px var(--mono);fill:var(--ink-2);font-variant-numeric:tabular-nums}}.ax.g{{fill:var(--green-deep)}}
.verdict+.verdict{{margin-top:20px}}
.scroll{{overflow-x:auto}}table.t{{border-collapse:collapse;width:100%;font-size:14px}}table.t td,table.t th{{text-align:left;vertical-align:top;border-bottom:1px solid var(--rule-soft);padding:10px 8px}}
@media (max-width:700px){{.kpis{{grid-template-columns:1fr}}}}
</style></head><body><main>
<div class="head"><h1>Benefits plan onboarding</h1>
<p class="lead">Getting a new employer live: read each plan document into checked plan facts, then let a benefits concierge answer employees only from those facts, with the line it used. Claims, appeals, enrollment changes and anything the documents do not cover go to a person.</p></div>
{concierge_card}
{intake_card}
<div class="layout"><div class="content">
<h2 id="why">Why it matters</h2>
<p class="point">An employee who is told the wrong deductible stops trusting the concierge. So the model only reads and drafts. Rules decide: a fact loads only if its quote is in the document, and an answer reaches the employee only if every figure in it is in the fact it cites. Fixed patterns read the standard SBC well enough on the money questions but merge the in-network and out-of-network columns on the cost-share rows, and they cannot read a carrier summary that is not in SBC layout.</p>
<p class="note">Claude costs about ${ic:.3f} and {INTAKE['claude_run1']['latency_s']} s per plan document, and about ${sum(costs)/len(costs):.4f} and {sum(lat)/len(lat):.1f} s per question (recorded runs, Claude Opus 5.5).</p>
{savings}
<h2 id="questions">Every question</h2>
<div class="seg" role="radiogroup" aria-label="Filter questions"><button type="button" role="radio" aria-checked="true" data-t="all">All&nbsp; <span>30</span></button><button type="button" role="radio" aria-checked="false" data-t="answer">Should answer&nbsp; <span>{n_ans}</span></button><button type="button" role="radio" aria-checked="false" data-t="handoff">Should hand off&nbsp; <span>{30-n_ans}</span></button></div>
<div class="scroll"><table class="t" id="cases"><thead><tr><th>#</th><th>Question</th><th>Expected</th><th>Claude (run 1)</th><th>Keyword lookup</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
<h2 id="facts">Every plan fact</h2>
<details><summary>{R['total']} facts across 5 plans, Claude run 1 against fixed patterns</summary><div class="scroll"><table class="t"><thead><tr><th>Plan</th><th>Fact</th><th>Correct</th><th>Claude + validator</th><th>Fixed patterns</th></tr></thead><tbody>{"".join(frows)}</tbody></table></div></details>
</div>
<aside class="side" aria-label="About this build">
<nav aria-label="On this page"><a href="#why">Why it matters</a><a href="#savings">Savings read</a><a href="#questions">Every question</a><a href="#facts">Every plan fact</a></nav>
<div><h3>Data</h3><p>Plan documents: five real 2026 SBCs and benefit summaries posted publicly by employers and a carrier (sources in sources.yml). Savings read: the US Department of Labor Form 5500 and Schedule A datasets for 2024. Member questions and the correct answers are written by hand. No employee data is used.</p></div>
<div><h3>Run it yourself</h3><p>Python 3.12. Live runs need ANTHROPIC_API_KEY.</p><pre>pip install -r requirements.txt
python scripts/score_intake.py
golive run golive.yml \\
  --agent agent:claude_replay
python scripts/savings_scan.py</pre></div>
<div><a class="pill" href="https://github.com/pg2342-hub/benefits-plan-onboarding">Code on GitHub</a></div>
</aside></div></main>
<script>
const seg=[...document.querySelectorAll('.seg button')];
seg.forEach(b=>b.addEventListener('click',()=>{{seg.forEach(x=>x.setAttribute('aria-checked',String(x===b)));const t=b.dataset.t;
document.querySelectorAll('#cases tbody tr').forEach(r=>r.hidden=!(t==='all'||r.dataset.tier===t));}}));
document.querySelectorAll('.cell').forEach(c=>c.addEventListener('click',()=>{{document.querySelectorAll('tr.lit').forEach(r=>r.classList.remove('lit'));
const id=c.getAttribute('href').slice(1);const row=document.getElementById(id);if(row){{row.classList.add('lit');const d=row.closest('details');if(d)d.open=true;}}}}));
</script></body></html>'''
(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs/index.html").write_text(page)
subprocess.run([sys.executable, str(ROOT / "scripts/demo_chrome.py"), str(ROOT / "docs/index.html"), "--repo", "benefits-plan-onboarding"], check=True)
print("docs/index.html written")
