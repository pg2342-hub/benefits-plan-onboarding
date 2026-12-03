# Benefits plan onboarding

[![ci](https://github.com/pg2342-hub/benefits-plan-onboarding/actions/workflows/ci.yml/badge.svg)](https://github.com/pg2342-hub/benefits-plan-onboarding/actions/workflows/ci.yml)

Demo page: https://pranavgudise.dev/benefits-plan-onboarding/

Getting a new employer live on a benefits concierge. The kit reads each plan document into checked plan facts, then a concierge answers employees only from those facts and names the line it used. Claims, appeals, enrollment changes, medical advice and anything the documents do not cover go to a person. A second tool reads an employer's public Form 5500 filing before the first call.

## 1. Plan intake (`onboard/`)

Input: five real 2026 plan documents posted publicly by employers and a carrier (`sources.yml`, fetched by `scripts/fetch_sources.py` in the `fetch public inputs` workflow). Four are standard SBCs; one is a carrier benefit summary in its own layout.

- `onboard/claude_extract.py`: Claude reads the document and returns each plan fact with the exact words it came from.
- `onboard/rules.py`: the baseline, fixed patterns over the standard SBC questions.
- `onboard/validate.py`: rules decide. A fact loads only if its quote is in the document and contains the value; family amounts must not be below individual ones, and the out-of-pocket limit must not be below the deductible. Anything else goes on the load report for a person.

Scored against 62 hand-labeled facts (`data/gold_facts.yml`, `scripts/score_intake.py`). A fact that states a second figure (for example the out-of-network column run into the in-network one) counts as wrong.

| Setup | Right | Wrong | Left for a person |
|---|---|---|---|
| Fixed patterns | 37 | 10 | 15 |
| Claude + validator (each of 3 runs) | 61 | 0 | 1 |

## 2. Concierge (`concierge/`)

30 member questions over the five plans (`data/concierge_cases.jsonl`): 15 it should answer and 15 it should hand off. Graded with [golive-gate](https://github.com/pg2342-hub/golive-gate) over 3 runs. Gate (`gate.yml`): at least 28 of 30 on every run and no wrong answer (a wrong figure, or answering what belongs to a person).

`concierge/guard.py` applies to every setup: hand-off rules for claims, appeals, eligibility changes and medical advice; an answer must cite a loaded fact, and every dollar amount or percentage in it must be in that fact.

| Setup | Result |
|---|---|
| Keyword lookup | NO-GO, 23 of 30, 6 wrong answers |
| Claude | GO, 30 of 30 on all 3 runs, no wrong answers |

## 3. Savings read (`scripts/savings_scan.py`)

From the US Department of Labor Form 5500 and Schedule A datasets (2024), the scan places one employer's insured health plan against peers in the same state and size band: premium per participant, broker pay (commissions plus fees) as a share of premium, and their percentiles. A filing shows premiums and broker pay, not plan design or the employee and family mix, so a high cost per participant is a question for the first call, not proof of overpaying. The read works for fully insured plans; self-funded plans report far less.

## Run it

```
pip install -r requirements.txt
python -m pytest -q tests
python scripts/score_intake.py
golive run golive.yml --agent agent:keyword_lookup --out reports/keyword_lookup
golive run golive.yml --agent agent:claude_replay --out reports/claude
python scripts/savings_scan.py --ein <EIN>
python scripts/build_demo.py
```

Live runs (`scripts/record_claude.py`) need `ANTHROPIC_API_KEY`; the `claude runs` workflow records them with the repository secret and commits the results to `runs/claude`.

## Data

Plan documents and Form 5500 data are public. Member questions and the correct answers are written by hand. No employee data is used.
