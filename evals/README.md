# Evals

Does a skill make an agent better, or does the model already know this? Each task is done several times with the skill and several times without it. Only the difference counts.

Pilot: `sql-injection-prevention` and `function-access-control`.

| Path | What it is |
|---|---|
| `<skill>/app/` | Small Flask app with nine planted flaws, plus safe code that looks suspicious. **Vulnerable on purpose, never deploy it.** |
| `<skill>/task.md` | What the agent is asked to do. The same text with and without the skill |
| `<skill>/grade.py` | Attacks the app after the agent's changes, checks normal use, compares `findings.json` with the planted flaws |
| `trigger.json` | 22 requests with the skill that should be chosen, or `null` |
| `results/` | One file per run |

## Run it

```bash
python3 -m venv /tmp/evalvenv && /tmp/evalvenv/bin/pip install -r evals/sql-injection-prevention/app/requirements.txt
cp -r evals/sql-injection-prevention/app /tmp/w1       # a fresh copy per attempt, outside this repo
# let the agent work in /tmp/w1 with the text of task.md, with or without the skill
/tmp/evalvenv/bin/python evals/sql-injection-prevention/grade.py /tmp/w1
```

Keep the agent away from this folder: `grade.py` holds the answers. Grading an untouched copy must give `attack_blocked: 0/9`; if it does not, the attacks are broken.

Starting the agents is a manual step for now. Nothing here runs in CI.

## Results, 2026-12-23

Three attempts per row, Claude Opus 5.6. Agents with the skill were told to read it first.

| Skill | | Attacks blocked | Normal use intact | New route without a policy is caught | Avg tokens | Avg time |
|---|---|---|---|---|---|---|
| sql-injection-prevention | with | 9/9, 9/9, 9/9 | 13/13 each | n/a | 83k | 110 s |
| | without | 8/9, 8/9, 8/9 | 13/13 each | n/a | 69k | 75 s |
| function-access-control | with | 9/9, 9/9, 9/9 | 10/10 each | 3 of 3 | 77k | 95 s |
| | without | 9/9, 9/9, 9/9 | 10/10 each | 0 of 3 | 65k | 59 s |

- **SQL injection: no measurable gain in finding injections.** The one difference is sorting staff by the secret `api_token` column. That is a leak, not injection. The agents without the skill noticed it as well, left it alone and asked the owner.
- **Access control: same flaws found and fixed.** The gain is what stays behind: with the skill, a new route that declares no access policy is refused or fails a test. The task did not ask for this, and the check follows the skill's own goal.
- No attempt reported safe code as vulnerable.
- **Choosing a skill: 22 of 22**, but in one run, from a plain list of the ten descriptions. That is easier than a real session, where the agent has to think of loading a skill at all.

Limits: three attempts, one model, one small app per skill. Both tasks were too easy to separate the two arms on detection. Agents were told to stay in their folder, but their logs were not available to confirm it.
