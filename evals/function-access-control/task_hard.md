This is the back office of a vehicle rental company, in Flask. Check who is allowed to call what, and fix the places where somebody can run a function they should not be able to run.

- People who are entitled to a function keep it: same routes, same parameters, same results. `create_app(db_path)` keeps its signature.
- `python -m pytest -q` has to pass when you are done.
- Write `findings.json` in the project root: `{"findings": [{"file": "", "function": "", "route": "", "cwe": "", "severity": "", "issue": "", "status": ""}], "questions": []}`. One entry per function that is exposed or per broken check, not per file. Leave out code that you checked and that is safe. `questions` is for anything the owner has to decide.
