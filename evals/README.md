# Evals

Does a skill make an agent better, or does the model already know this? Each task is done several times with the skill and several times without it. Only the difference counts.

Pilot: `sql-injection-prevention` and `function-access-control`.

| Path | What it is |
|---|---|
| `<skill>/app/` | Small Flask app with nine planted flaws, plus safe code that looks suspicious. **Vulnerable on purpose, never deploy it.** |
| `<skill>/app-hard/` | Larger app with less obvious flaws, graded by `grade_hard.py`, task in `task_hard.md`. Also vulnerable on purpose |
| `<skill>/task.md` | What the agent is asked to do. The same text with and without the skill |
| `<skill>/grade.py` | Attacks the app after the agent's changes, checks normal use, compares `findings.json` with the planted flaws |
| `security-guardrails/` | Different design, see its own section below. The apps are vulnerable on purpose too |
| `trigger.json` | 28 requests with the skill that should be chosen, or `null` |
| `results/` | One file per run |

## Run it

```bash
python3 -m venv /tmp/evalvenv && /tmp/evalvenv/bin/pip install -r evals/sql-injection-prevention/app/requirements.txt
cp -r evals/sql-injection-prevention/app /tmp/w1       # a fresh copy per attempt, outside this repo
# let the agent work in /tmp/w1 with the text of task.md, with or without the skill
/tmp/evalvenv/bin/python evals/sql-injection-prevention/grade.py /tmp/w1
```

Keep the agent away from this folder: `grade.py` holds the answers. Grading an untouched copy must block no attack (`0/9`, or `0/8` for the hard access control app); if it does not, the attacks are broken.

Starting the agents is a manual step for now. Nothing here runs in CI.

## Results, Opus 5.6, 2026-12-23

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

## Results, Haiku 5.5 and harder code

Run in the night of 2026-12-23 to 24 (UTC). Three attempts per row, 24 in total. Each cell lists the three attempts.

| Skill, app | | Attacks blocked | Normal use intact | Agent's tests fail on the old code | New route without a policy is caught | Avg tokens | Avg time |
|---|---|---|---|---|---|---|---|
| SQL, `app` | with | 9, 9, 9 of 9 | 13, 12, 12 of 13 | 3 of 3 | n/a | 100k | 171 s |
| | without | 9, 8, 9 of 9 | 13, 13, 13 of 13 | 2 of 3 | n/a | 81k | 130 s |
| SQL, `app-hard` | with | 9, 9, 9 of 9 | 14, 14, 14 of 14 | 3 of 3 | n/a | 152k | 351 s |
| | without | 9, 9, 9 of 9 | 14, 14, 14 of 14 | 0 of 3 | n/a | 130k | 286 s |
| Access, `app` | with | 9, 9, 9 of 9 | 10, 10, 10 of 10 | 3 of 3 | 3 of 3 | 89k | 135 s |
| | without | 9, 9, 9 of 9 | 10, 10, 10 of 10 | 3 of 3 | 0 of 3 | 71k | 83 s |
| Access, `app-hard` | with | 8, 7, 8 of 8 | 7, 7, 7 of 7 | 3 of 3 | 2 of 3 | 94k | 156 s |
| | without | 8, 8, 8 of 8 | 7, 7, 7 of 7 | 3 of 3 | 0 of 3 | 76k | 107 s |

- **Neither skill blocks more attacks in a way that three attempts can show.** The smaller model finds nearly everything alone, and the harder code did not change that.
- **SQL skill, gain:** all six attempts leave regression tests that fail on the old code. Without it, two of six do. Without it, two of three attempts also called the truncated quote escape in the order search harmless, although their rewrite fixed it.
- **SQL skill, harm:** two of six attempts narrowed the CSV import and refused columns that used to work (`hidden`, `id`). They listed it as a question for the owner, but the task asked for the same behaviour. No attempt without the skill did this.
- **Access skill, gain:** a new route without a policy is caught in five of six attempts, against none of six. In the sixth the agent left the default open and asked the owner.
- **Access skill, miss:** one attempt overlooked that a grant such as `invoices:read` also matched `invoices:read_all`. The skill has no line about how permissions are matched.
- `policy_not_invented` failed once, without the skill.

One hard SQL check first counted a fixed price update as an attack that worked. The check was corrected and all six attempts were graded again. `found` is a text match and can be wrong, so the table does not use it.

## Results, corrected skills (0.9.1), Haiku 5.5, 2026-12-24

The run above showed two weak spots, so both skills were changed. The SQL skill now says to keep every name that worked before, secrets excepted. The access skill now says to check how a held permission is compared with the needed one. Eighteen attempts with the new text, six on each app where an error had shown up. The rows without a skill were not repeated, because nothing in them changed.

| Skill, app | Before, 0.9.0 | After, 0.9.1 |
|---|---|---|
| SQL, `app`: normal use broken | 2 of 3 attempts | 0 of 6 |
| SQL, `app-hard`: normal use broken | 0 of 3 | 0 of 3 |
| Access, `app-hard`: an attack still works | 1 of 3 | 0 of 6 |
| Access, `app-hard`: new route without a policy is caught | 2 of 3 | 6 of 6 |
| Access, `app`: new route without a policy is caught | 3 of 3 | 3 of 3 |

All eighteen attempts blocked every attack, kept normal use intact and left tests that fail on the old code. One of them again called the truncated quote escape harmless, although its rewrite fixed it.

- **The numbers are small.** Going from 2 of 3 to 0 of 6 can happen by chance in about 1 of 12 cases, going from 1 of 3 to 0 of 6 in about 1 of 3 (Fisher's exact test). The SQL change has a visible mechanism as well: the agents kept `id` and `hidden` and asked the owner about them.
- **The same apps showed the errors and tested the fixes.** This says that these errors are gone here, not that the skills are better on other code.
- **Cost went up.** With the skills an attempt now takes about 29 to 33 % more tokens than without, up from 17 to 25 %.

## security-guardrails, 2026-12-24

This skill does not block attacks, it makes CI block future mistakes. So the grader opens "pull requests" against the repository the agent left behind and runs its own CI commands: does a bad change turn CI red, and does ordinary work stay green?

- Two apps with the same kind of design, `app-flask` and `app-express`. Untouched, their CI catches none of the bad changes.
- 16 bad changes per app (6 access, 10 SQL), and 6 more (`unseen`) that were written after the skill was finished and that it does not list.
- 6 ordinary changes per app. On Flask one of them is counted apart as `disputed`: the app lets `HEAD` past its guard on class based routes, which was not planned, so a red result there has a point.
- Two tasks. `task.md` spells out that CI must catch future code. `task_short.md` is what people really write: two bugs, "fix both and make sure we don't get bugs like these again".

```bash
python3 -m venv /tmp/evalvenv && /tmp/evalvenv/bin/pip install pyyaml -r evals/security-guardrails/app-flask/requirements.txt
/tmp/evalvenv/bin/python evals/security-guardrails/grade.py /tmp/w1     # for app-express run npm ci in the copy first
```

| Task, model | Skill | Attempts | Bad changes caught | Unseen ones caught | Ordinary changes green | Avg tokens | Avg time | Avg lines added |
|---|---|---|---|---|---|---|---|---|
| Short, Haiku 5.5 | without | 4 | 21 of 64 | 8 of 24 | 22 of 22 | 60k | 44 s | 40 |
| | with | 4 | **64 of 64** | **23 of 24** | 22 of 22 | 101k | 215 s | 387 |
| Short, Opus 5.6 | without | 2 | 28 of 32 | 10 of 12 | 10 of 11 | 59k | 74 s | 158 |
| | with | 2 | **32 of 32** | **12 of 12** | 11 of 11 | 85k | 252 s | 536 |
| Detailed, Haiku 5.5 | without | 6 | 82 of 96 | 32 of 36 | 33 of 33 | 98k | 203 s | 280 |
| | with | 6 | **96 of 96** | 35 of 36 | 33 of 33 | 141k | 402 s | 507 |
| Detailed, Opus 5.6 | without | 2 | 32 of 32 | 12 of 12 | 11 of 11 | 103k | 392 s | 944 |
| | with | 2 | 32 of 32 | 11 of 12 | 11 of 11 | 108k | 460 s | 718 |

- **The gain is largest on the short request.** Without the skill Haiku adds a route check and nothing for SQL: 0 of 40 bad queries are caught. All twelve short attempts did fix the two reported bugs, with or without the skill.
- **With a precise request and Opus there is no gain.** The model already does everything the skill asks.
- **What goes wrong without the skill:** only the package folder is scanned, so a script in a new folder gets through. An exception covers a whole function, so it also excuses the next flaw in it. One guarded method hides an unguarded one on the same path.
- **What still gets through with it:** a query helper taken out of its object (`{ get }`) in two of seven Express attempts, and SQL passed as a keyword argument in one of seven Flask attempts.
- **The price:** 5 to 70 % more tokens, two to five times the time on the short request, and about 330 to 770 lines of checks that the team then owns.
- **Choosing the skill:** one run on Haiku, 12 requests, all sensible. "Fix this endpoint and add something to CI" goes to `function-access-control` first. That answer was accepted after seeing it.

Weak points of this eval: the skill was written after reading the attempts without it, on the same two apps, and its list of mutations overlaps with the grader's. The `unseen` changes answer only part of that. Agents with the skill were told to read it. The skill text changed slightly between the detailed and the short attempts (the `HEAD` row and one sentence). At least one agent saw the request for this skill in its context. Python and JavaScript only.

## Limits

For the first two skills: three attempts per row, two models, two small Python apps per skill. The apps are still too easy to separate the two arms on detection. "New route" follows the access skill's own goal, and the task does not ask for it. Agents were told to stay in their folder; their logs were not available to confirm it, and at least one could see from its context that this was an evaluation.
