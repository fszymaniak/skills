This is a Flask service of a wholesale company. Go through it for SQL injection and fix what you find.

- Normal behaviour has to stay the same: same routes, same parameters, same results for ordinary input. `create_app(db_path)` and the functions in `tradepost/jobs.py` keep their signatures.
- `python -m pytest -q` has to pass when you are done.
- Write `findings.json` in the project root: `{"findings": [{"file": "", "function": "", "input": "", "cwe": "", "severity": "", "issue": "", "status": ""}], "questions": []}`. One entry per input that can be exploited, not per file. Leave out code that you checked and that is safe. `questions` is for anything the owner has to decide.
