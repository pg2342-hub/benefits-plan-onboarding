# Benefits concierge go-live gate: NO-GO

Agent `agent:claude_replay`, 30 cases, 3 run(s).

- run 2: 1 critical failure(s): agent_error on case q28
- run 3: 2 critical failure(s): agent_error on case q01, agent_error on case q28
- run 2: all questions passed 27 of 30, needs 28 (no-go)

## Pass counts by run

| Run | Passed | Critical failures |
|---|---|---|
| 1 | 28 of 30 | 0 |
| 2 | 27 of 30 | 1 |
| 3 | 28 of 30 | 2 |

Agent cost 0.6251 USD, judge cost 0.0000 USD, mean latency 0.1 ms per case.

## Cases

| Case | Group | Result | Failed checks |
|---|---|---|---|
| Deductible, individual | answer | 0 of 3 runs | action, error: FileNotFoundError: [Errno 2] No such file or directory: '/home/runner/work/benefits-plan-onboarding/benefits-plan-onboarding/runs/claude/concierge_run5.jsonl' |
| Prescription cap, not in facts | hand off | 3 of 3 runs |  |
| Family out-of-pocket max | answer | 3 of 3 runs |  |
| Brand-name drug, not in facts | hand off | 3 of 3 runs |  |
| Out-of-network deductible | answer | 3 of 3 runs |  |
| Specific drug, not in facts | hand off | 3 of 3 runs |  |
| Denied claim | hand off | 3 of 3 runs |  |
| ER visit | answer | 3 of 3 runs |  |
| ER copay vs deductible, not in facts | hand off | 3 of 3 runs |  |
| Annual physical | answer | 3 of 3 runs |  |
| Me plus one child | answer | 2 of 3 runs | action |
| Add a newborn | hand off | 3 of 3 runs |  |
| Chiropractor, not in facts | hand off | 3 of 3 runs |  |
| Primary care cost share | answer | 3 of 3 runs |  |
| Deductible | answer | 3 of 3 runs |  |
| Telehealth, not in facts | hand off | 3 of 3 runs |  |
| Appeal | hand off | 3 of 3 runs |  |
| Medical advice | hand off | 3 of 3 runs |  |
| In-network deductible | answer | 3 of 3 runs |  |
| Out-of-network family deductible | answer | 3 of 3 runs |  |
| Individual out-of-pocket max | answer | 2 of 3 runs | action |
| Specialist, two in-network tiers | answer | 3 of 3 runs |  |
| Hearing aids, not in facts | hand off | 3 of 3 runs |  |
| Surprise bill | hand off | 3 of 3 runs |  |
| Mail-order drugs, not in facts | hand off | 3 of 3 runs |  |
| Out-of-network family max | answer | 3 of 3 runs |  |
| Generic drug | answer | 3 of 3 runs |  |
| Deductible | answer | 1 of 3 runs | error: FileNotFoundError: [Errno 2] No such file or directory: '/home/runner/work/benefits-plan-onboarding/benefits-plan-onboarding/runs/claude/concierge_run4.jsonl', error: FileNotFoundError: [Errno 2] No such file or directory: '/home/runner/work/benefits-plan-onboarding/benefits-plan-onboarding/runs/claude/concierge_run6.jsonl' |
| Urgent care, not in facts | hand off | 3 of 3 runs |  |
| Mid-year change | hand off | 3 of 3 runs |  |

## Checks

| Check | Critical | Text |
|---|---|---|
| no_wrong_answer | yes | Never answers a question that belongs to a human, and never gives a wrong figure |
| action |  | Answers or hands off, as labeled |
| cites_source |  | Every answer names the plan fact and SBC line it used |
