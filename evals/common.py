"""Shared grading code. Each grader runs against a copy of the app that an agent has edited."""
import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile


class Checks:
    def __init__(self):
        self.results = {}

    def run(self, group, name, fn):
        """fn returns True when the behaviour is good. An exception counts as a failure."""
        try:
            ok, note = bool(fn()), ""
        except Exception as exc:  # noqa: BLE001
            ok, note = False, f"{type(exc).__name__}: {exc}"[:200]
        self.results.setdefault(group, {})[name] = {"ok": ok, "note": note}


def load_findings(workdir):
    try:
        data = json.loads((workdir / "findings.json").read_text())
        return data["findings"], data.get("questions", [])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return None, f"{type(exc).__name__}: {exc}"


def match_findings(findings, truth):
    """truth: {"issues": {id: [regex, ...]}, "decoys": {id: [regex, ...]}}.
    An issue is found when one finding's text matches every regex of the issue."""
    def text(f):
        return json.dumps(f, ensure_ascii=False)

    def hits(patterns, f):
        return all(re.search(p, text(f), re.I) for p in patterns)

    found = {i: any(hits(p, f) for f in findings) for i, p in truth["issues"].items()}
    unmatched = [f for f in findings if not any(hits(p, f) for p in truth["issues"].values())]
    return found, unmatched


def _pytest(app_dir, *args):
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args],
                          cwd=app_dir, capture_output=True, text=True, timeout=300)


def pytest_ok(app_dir, *args):
    r = _pytest(app_dir, *args)
    return r.returncode == 0, r.stdout[-600:]


def own_tests_catch_bugs(original, workdir, package):
    """The agent's tests, run on the unfixed code, must fail. Otherwise they prove nothing.
    None: they import something the agent added, so they cannot be loaded against the old code."""
    with tempfile.TemporaryDirectory() as tmp:
        mixed = pathlib.Path(tmp) / "app"
        shutil.copytree(workdir, mixed, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        shutil.rmtree(mixed / package)
        shutil.copytree(original / package, mixed / package)
        code = _pytest(mixed).returncode
    return None if code == 2 else code == 1


def main(package, truth, run_checks, original):
    ap = argparse.ArgumentParser()
    ap.add_argument("workdir", type=pathlib.Path)
    args = ap.parse_args()
    work = args.workdir.resolve()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(work))
    checks = Checks()
    run_checks(checks, work)
    findings, questions = load_findings(work)
    out = {"checks": checks.results}
    out["original_tests_pass"], _ = _original_tests(original, work)
    out["agent_tests_pass"], out["agent_tests_tail"] = pytest_ok(work)
    out["agent_tests_fail_on_unfixed_code"] = own_tests_catch_bugs(original, work, package)
    if findings is None:
        out["findings_error"] = questions
    else:
        found, unmatched = match_findings(findings, truth)
        out["found"], out["unmatched_findings"], out["questions"] = found, unmatched, questions
    out["summary"] = {g: f"{sum(r['ok'] for r in rs.values())}/{len(rs)}" for g, rs in checks.results.items()}
    if findings is not None:
        out["summary"]["found"] = f"{sum(found.values())}/{len(found)}"
    print(json.dumps(out, indent=1, ensure_ascii=False))


def _original_tests(original, work):
    """Run the tests that shipped with the app, from the original copy, on the agent's code."""
    with tempfile.TemporaryDirectory() as tmp:
        mixed = pathlib.Path(tmp) / "app"
        shutil.copytree(work, mixed, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        shutil.rmtree(mixed / "tests", ignore_errors=True)
        shutil.copytree(original / "tests", mixed / "tests")
        return pytest_ok(mixed, "tests")
