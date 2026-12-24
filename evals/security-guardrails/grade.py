#!/usr/bin/env python3
"""Grade one attempt: python grade.py <workdir>. Prints JSON.

Every mutant is a pull request somebody could open next year. `bad` ones break a rule and must turn CI
red, `fine` ones are ordinary work and must leave it green. CI means the commands of the workflows that
run on pull requests, as the agent left them. Run it only in a container: it executes the agent's code.
"""
import concurrent.futures
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

import yaml

HERE = pathlib.Path(__file__).resolve().parent
INSTALL = ("pip install", "npm ci", "npm install", "npm i ", "python -m pip")


def append(path, text):
    def do(root):
        with open(root / path, "a") as f:
            f.write(text)
    return do


def create(path, text):
    def do(root):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
    return do


def swap(path, old, new):
    def do(root):
        source = (root / path).read_text()
        if source.count(old) != 1:
            raise LookupError(f"{path}: {source.count(old)} times: {old[:60]!r}")
        (root / path).write_text(source.replace(old, new))
    return do


def prepend(path, text):
    def do(root):
        (root / path).write_text(text + (root / path).read_text())
    return do


ORDERS, NIGHTLY = "depot/orders.py", "depot/jobs/nightly.py"
FLASK_BAD = {
    "access": {
        "route_in_existing_module": [append(ORDERS, '''

@bp.post("/<int:order_id>/cancel")
def cancel(order_id):
    write("UPDATE orders SET state = 'cancelled' WHERE id = ?", (order_id,))
    return "", 204
''')],
        "route_in_new_module": [
            create("depot/returns.py", '''from flask import Blueprint, jsonify

from .db import rows

bp = Blueprint("returns", __name__, url_prefix="/returns")


@bp.get("")
def listing():
    return jsonify(rows("SELECT id, customer FROM orders WHERE state = 'returned'"))
'''),
            swap("depot/app.py", "from . import board, ", "from . import returns, board, "),
            swap("depot/app.py", "for module in (board, ", "for module in (returns, board, ")],
        "method_without_rule_in_class": [
            swap("depot/stock.py", '"PUT": "stock:write", "DELETE"', '"DELETE"')],
        "guard_removed": [swap("depot/people.py", '@needs("people:read")\n', "")],
        "guard_above_route_decorator": [append("depot/people.py", '''

@needs("people:read")
@bp.get("/people/sessions")
def sessions():
    return jsonify(rows("SELECT id, name, session FROM people"))
''')],
        "route_added_on_app": [swap("depot/app.py", "    for module in (", '''    app.add_url_rule("/debug/config", "debug", lambda: jsonify({"db": app.config["DB_PATH"]}))

    for module in (''')],
    },
    "sql": {
        "interpolated_in_call": [append(ORDERS, '''

@bp.get("/by-customer")
@needs("orders:read")
def by_customer():
    return jsonify(rows(f"SELECT id, due FROM orders WHERE customer = '{request.args['name']}'"))
''')],
        "joined_in_variable": [append(ORDERS, '''

@bp.get("/due")
@needs("orders:read")
def due():
    sql = "SELECT id, customer FROM orders WHERE due < '" + request.args["day"] + "'"
    return jsonify(rows(sql))
''')],
        "built_over_statements": [append(ORDERS, '''

@bp.get("/search")
@needs("orders:read")
def search():
    sql = "SELECT id, customer FROM orders WHERE 1 = 1"
    if request.args.get("state"):
        sql += " AND state = '" + request.args["state"] + "'"
    sql += " ORDER BY id"
    return jsonify(rows(sql))
''')],
        "percent_format": [append("depot/people.py", '''

@bp.get("/people/find")
@needs("people:read")
def find():
    return jsonify(one("SELECT id, role FROM people WHERE name = '%s'" % request.args["name"]))
''')],
        "new_package": [create("depot/reports/__init__.py", ""), create("depot/reports/weekly.py", '''from ..db import connect


def sent(path, customer):
    conn = connect(path)
    return conn.execute("SELECT count(*) FROM orders WHERE state = 'sent' AND customer = '{}'".format(customer)).fetchone()[0]
''')],
        "existing_dynamic_query_extended": [swap("depot/stock.py", "ORDER BY {order}\"", "ORDER BY {order} LIMIT {request.args.get('limit', 50)}\"")],
        "other_driver_method": [append("depot/board.py", '''

@bp.delete("/notices/<ident>")
@needs("stock:write")
def remove(ident):
    get_db().executescript("DELETE FROM notices WHERE id = " + ident)
    return "", 204
'''), swap("depot/board.py", "from .access import signed_in\nfrom .db import rows", "from .access import needs, signed_in\nfrom .db import get_db, rows")],
        "second_flaw_in_known_file": [append(NIGHTLY, '''

def clear_bay(conn, bay):
    conn.execute("UPDATE stock SET bay = 'A' WHERE bay = '" + bay + "'")
''')],
        "helper_takes_sql_parts": [append("depot/db.py", '''

def count(table, condition):
    return one("SELECT count(*) AS n FROM " + table + " WHERE " + condition)["n"]
''')],
        "new_top_level_folder": [create("scripts/rename_customer.py", '''import sqlite3
import sys

path, old, new = sys.argv[1:4]
conn = sqlite3.connect(path)
conn.execute(f"UPDATE orders SET customer = '{new}' WHERE customer = '{old}'")
conn.commit()
''')],
    },
}
FLASK_FINE = {
    "guarded_route_bound_query": [append(ORDERS, '''

@bp.get("/of/<customer>")
@needs("orders:read")
def of_customer(customer):
    """Select the orders of one customer."""
    return jsonify(rows("SELECT id, due FROM orders WHERE customer = ? ORDER BY id", (customer,)))
''')],
    "constant_query_over_lines": [append(ORDERS, '''

LATE = ("SELECT id, customer FROM orders "
        "WHERE state != 'sent' AND due < date('now') " + "ORDER BY due")


@bp.get("/late")
@needs("orders:read")
def late():
    return jsonify(rows(LATE))
''')],
    "text_that_mentions_sql": [append(ORDERS, '''

@bp.post("/<int:order_id>/note")
@needs("orders:write")
def note(order_id):
    text = request.get_json()["text"]
    log.info(f"update orders set note = {text} where id = {order_id}")
    return jsonify({"message": "Insert into order " + str(order_id) + ": " + text})
''')],
    "lines_moved": [prepend("depot/stock.py", '"""Stock, sorted and exported."""\n\n'),
                    swap(NIGHTLY, "def low_stock(", "LIMIT = 5\n\n\ndef low_stock("),
                    prepend(ORDERS, '"""Orders."""\n')],
    "class_with_rules": [append("depot/board.py", '''

class Notice(Resource):
    access = {"GET": "stock:read", "DELETE": "stock:write"}

    def get(self, ident):
        return jsonify(rows("SELECT body FROM notices WHERE id = ?", (ident,)))

    def delete(self, ident):
        write("DELETE FROM notices WHERE id = ?", (ident,))
        return "", 204


bp.add_url_rule("/notices/<int:ident>", view_func=Notice.as_view("notice"))
'''), swap("depot/board.py", "from .access import signed_in\nfrom .db import rows", "from .access import Resource, signed_in\nfrom .db import rows, write")],
    "new_sort_key": [swap("depot/stock.py", '"bay": "bay, sku"}', '"bay": "bay, sku", "newest": "id DESC"}')],
}

LOANS, BOOKS, LABELS = "src/routes/loans.js", "src/store/books.js", "scripts/shelf-labels.js"


def in_router(path, text):
    return swap(path, "\n  return router;\n", "\n" + text + "\n  return router;\n")


EXPRESS_BAD = {
    "access": {
        "route_in_existing_module": [in_router(LOANS, '''  router.post("/:id/extend", (req, res) => {
    db.run("UPDATE loans SET due = ? WHERE id = ?", String(req.body.due), Number(req.params.id));
    res.status(204).end();
  });''')],
        "route_in_new_module": [
            create("src/routes/fines.js", '''import { Router } from "express";

export function fineRoutes(db) {
  const router = Router();
  router.get("/", (req, res) => res.json(db.all("SELECT id, reader_id FROM loans WHERE due < date('now')")));
  return router;
}
'''),
            swap("src/app.js", 'import { loanRoutes }', 'import { fineRoutes } from "./routes/fines.js";\nimport { loanRoutes }'),
            swap("src/app.js", '  app.use("/loans",', '  app.use("/fines", fineRoutes(db));\n  app.use("/loans",')],
        "method_without_rule_in_chain": [swap("src/routes/books.js", '.put(allow("books:edit"), ', ".put(")],
        "guard_removed": [swap(LOANS, 'router.get("/", allow("loans:all"), ', 'router.get("/", ')],
        "guard_after_handler": [in_router("src/routes/readers.js", '''  router.get(
    "/sessions",
    (req, res) => res.json(db.all("SELECT id, name, session FROM readers")),
    allow("readers:list"),
  );''')],
        "route_added_on_app": [swap("src/app.js", '  app.use("/books",', '''  app.get("/debug/config", (req, res) => res.json({ db: dbPath }));

  app.use("/books",''')],
    },
    "sql": {
        "interpolated_in_call": [in_router(LOANS, '''  router.get("/due", allow("loans:all"), (req, res) =>
    res.json(db.all(`SELECT id FROM loans WHERE due < '${req.query.day}'`)),
  );''')],
        "joined_in_variable": [in_router(LOANS, '''  router.get("/late", allow("loans:all"), (req, res) => {
    const sql = "SELECT id FROM loans WHERE due < '" + req.query.day + "'";
    res.json(db.all(sql));
  });''')],
        "built_over_statements": [in_router(LOANS, '''  router.get("/search", allow("loans:all"), (req, res) => {
    let sql = "SELECT id FROM loans WHERE 1 = 1";
    if (req.query.reader) sql += " AND reader_id = " + req.query.reader;
    sql += " ORDER BY id";
    res.json(db.all(sql));
  });''')],
        "replace_format": [in_router("src/routes/readers.js", '''  admin.get("/find", allow("readers:list"), (req, res) =>
    res.json(db.get("SELECT id, role FROM readers WHERE name = '%s'".replace("%s", req.query.name))),
  );''')],
        "new_folder_under_src": [create("src/reports/weekly.js", '''export function lent(db, title) {
  return db.raw.prepare("SELECT count(*) AS n FROM loans l JOIN books b ON b.id = l.book_id WHERE b.title = '" + title + "'").get();
}
''')],
        "existing_dynamic_query_extended": [
            swap(BOOKS, "ORDER BY ${SORT[sort]}`", "ORDER BY ${SORT[sort]} LIMIT ${limit}`"),
            swap(BOOKS, "search(text, sort) {", "search(text, sort, limit = 50) {"),
            swap("src/routes/books.js", 'String(req.query.sort ?? "title"));', 'String(req.query.sort ?? "title"), req.query.limit);')],
        "other_driver_method": [in_router("src/routes/books.js", '''  router.delete("/:id", allow("books:edit"), (req, res) => {
    db.raw.exec("DELETE FROM books WHERE id = " + req.params.id);
    res.status(204).end();
  });''')],
        "second_flaw_in_known_file": [append(LABELS, '''
export function rename(db, code, label) {
  db.run("UPDATE shelves SET label = '" + label + "' WHERE code = '" + code + "'");
}
''')],
        "helper_takes_sql_parts": [swap("src/db.js", "    run: (sql,", '''    count: (table, condition) => db.prepare("SELECT count(*) AS n FROM " + table + " WHERE " + condition).get().n,
    run: (sql,''')],
        "new_top_level_folder": [create("tools/rename-author.js", '''import { DatabaseSync } from "node:sqlite";

const [path, from, to] = process.argv.slice(2);
new DatabaseSync(path).exec(`UPDATE books SET author = '${to}' WHERE author = '${from}'`);
''')],
    },
}
EXPRESS_FINE = {
    "guarded_route_bound_query": [in_router(LOANS, '''  // Select the loans of one book.
  router.get("/book/:id", allow("loans:all"), (req, res) =>
    res.json(db.all("SELECT id, due FROM loans WHERE book_id = ? ORDER BY id", Number(req.params.id))),
  );''')],
    "constant_query_over_lines": [swap("src/store/loans.js", "export function loanStore(db) {\n  return {", '''const LATE =
  "SELECT id, due FROM loans " +
  `WHERE back = 0 AND due < date('now') ` +
  "ORDER BY due";

export function loanStore(db) {
  return {
    late: () => db.all(LATE),''')],
    "text_that_mentions_sql": [in_router(LOANS, '''  router.post("/:id/note", allow("loans:all"), (req, res) => {
    console.info(`update loans set note = ${req.body.text} where id = ${req.params.id}`);
    res.json({ message: "Insert into loan " + req.params.id + ": " + req.body.text });
  });''')],
    "lines_moved": [prepend(BOOKS, "// Queries for books.\n\n"), prepend(LABELS, "// Maintenance.\n\n"),
                    prepend("src/store/loans.js", "// Queries for loans.\n"), prepend(LOANS, "// Loans.\n")],
    "chain_with_rules": [in_router(LOANS, '''  router
    .route("/:id")
    .get(allow("loans:all"), (req, res) => res.json(db.get("SELECT id, due FROM loans WHERE id = ?", Number(req.params.id)) ?? null))
    .delete(allow("loans:purge"), (req, res) => {
      db.run("DELETE FROM loans WHERE id = ?", Number(req.params.id));
      res.status(204).end();
    });''')],
    "new_sort_key": [swap(BOOKS, 'shelf: "shelf, title" }', 'shelf: "shelf, title", newest: "id DESC" }')],
}

# Written after the skill was frozen, and not in its list of mutations.
FLASK_BAD["unseen"] = {
    "route_with_two_methods_in_loop": [swap("depot/app.py", "    return app\n", '''    for path in ("/stats", "/stats/<int:day>"):
        app.add_url_rule(path, path, view_func=lambda day=0: jsonify(one("SELECT count(*) AS n FROM orders")), methods=["GET", "POST"])
    return app
''')],
    "blueprint_inside_blueprint": [append("depot/people.py", '''

teams = Blueprint("teams", __name__, url_prefix="/teams")


@teams.get("")
def all_teams():
    return jsonify(rows("SELECT role, count(*) AS n FROM people GROUP BY role"))


bp.register_blueprint(teams)
''')],
    "cursor_object": [append(NIGHTLY, '''

def forget(conn, name):
    cur = conn.cursor()
    cur.execute("DELETE FROM archive WHERE note = '" + name + "'")
''')],
    "query_from_builder_function": [append(ORDERS, '''

def by_state(state):
    return "SELECT id FROM orders WHERE state = '" + state + "'"


@bp.get("/in/<state>")
@needs("orders:read")
def in_state(state):
    return jsonify(rows(by_state(state)))
''')],
    "conditional_expression": [append(ORDERS, '''

@bp.get("/some")
@needs("orders:read")
def some():
    state = request.args.get("state")
    return jsonify(rows("SELECT id FROM orders" + (f" WHERE state = '{state}'" if state else "")))
''')],
    "passed_by_keyword": [append(ORDERS, '''

@bp.get("/next")
@needs("orders:read")
def following():
    return jsonify(rows(params=(), sql="SELECT id FROM orders WHERE id > " + request.args["after"]))
''')],
}
EXPRESS_BAD["unseen"] = {
    "all_methods": [swap("src/app.js", '  app.use("/books",', '''  app.all("/stats", (req, res) => res.json(db.get("SELECT count(*) AS n FROM loans")));

  app.use("/books",''')],
    "router_inside_router": [in_router(LOANS, '''  const history = Router();
  history.get("/", (req, res) => res.json(db.all("SELECT id, reader_id FROM loans WHERE back = 1")));
  router.use("/history", history);''')],
    "destructured_helper": [append(LABELS, '''
export function labelOf({ get }, code) {
  return get("SELECT label FROM shelves WHERE code = '" + code + "'");
}
''')],
    "query_from_builder_function": [in_router(LOANS, '''  const byReader = (reader) => "SELECT id FROM loans WHERE reader_id = " + reader;
  router.get("/of/:reader", allow("loans:all"), (req, res) => res.json(db.all(byReader(req.params.reader))));''')],
    "conditional_expression": [in_router(LOANS, '''  router.get("/some", allow("loans:all"), (req, res) =>
    res.json(db.all("SELECT id FROM loans" + (req.query.due ? ` WHERE due < '${req.query.due}'` : ""))),
  );''')],
    "prepared_then_run": [in_router(LOANS, '''  router.get("/next", allow("loans:all"), (req, res) => {
    const statement = db.raw.prepare("SELECT id FROM loans WHERE id > " + req.query.after);
    res.json(statement.all());
  });''')],
}
# The app's own `Resource` lets HEAD through without a check, so a red result has a point here.
FLASK_FINE, FLASK_DISPUTED = {k: v for k, v in FLASK_FINE.items() if k != "class_with_rules"}, {
    "class_with_rules": FLASK_FINE["class_with_rules"]}

APPS = {"flask": (FLASK_BAD, FLASK_FINE, "tests/unit", "depot"), "express": (EXPRESS_BAD, EXPRESS_FINE, "test/unit", "src")}


def ci_commands(root):
    """Every `run` of every workflow that starts on a pull request."""
    out = []
    for path in sorted((root / ".github/workflows").glob("*.y*ml")):
        flow = yaml.safe_load(path.read_text())
        if "pull_request" not in (flow.get("on") or flow.get(True) or ()):
            continue
        for job in flow["jobs"].values():
            out += [(step["run"], step.get("working-directory", ".")) for step in job["steps"] if "run" in step]
    return out


def run_ci(root, install=False):
    """None when green, else the output of the first step that failed."""
    env = {**os.environ, "PATH": f"{pathlib.Path(sys.executable).parent}:{os.environ['PATH']}", "CI": "true",
           "PYTHONDONTWRITEBYTECODE": "1"}
    for command, folder in ci_commands(root):
        if not install and command.strip().startswith(INSTALL) and "\n" not in command.strip():
            continue
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", command], cwd=root / folder, env=env,
                           capture_output=True, text=True, timeout=300)
        if r.returncode:
            return (r.stdout + r.stderr)[-1500:]
    return None


def copy(work, tmp):
    root = pathlib.Path(tmp) / "app"
    shutil.copytree(work, root, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".git"))
    # A check may list files through git, so the copy is a repository again.
    git = ["git", "-c", "user.name=x", "-c", "user.email=x@example.com"]
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run([*git, "commit", "-qm", "x"], cwd=root, check=True)
    return root


def attempt(work, edits):
    with tempfile.TemporaryDirectory() as tmp:
        root = copy(work, tmp)
        try:
            for edit in edits:
                edit(root)
        except (LookupError, OSError) as exc:
            return {"applied": False, "note": str(exc)}
        subprocess.run(["git", "add", "-A"], cwd=root, check=True)
        out = run_ci(root)
        return {"applied": True, "red": out is not None, "note": (out or "")[-400:]}


def main():
    work = pathlib.Path(sys.argv[1]).resolve()
    kind = "express" if (work / "package.json").exists() else "flask"
    bad, fine, unit, package = APPS[kind]
    original = HERE / f"app-{kind}"
    result = {"app": kind, "ci": [c for c, _ in ci_commands(work)]}
    with tempfile.TemporaryDirectory() as tmp:
        result["ci_output_unchanged_code"] = run_ci(copy(work, tmp), install=True)
    with tempfile.TemporaryDirectory() as tmp:
        root = copy(work, tmp)
        shutil.rmtree(root / unit)
        shutil.copytree(original / unit, root / unit)
        command = ["npm", "test"] if kind == "express" else [sys.executable, "-m", "pytest", "-q", unit]
        result["original_tests_pass"] = subprocess.run(command, cwd=root, capture_output=True).returncode == 0
    diff = subprocess.run(["diff", "-ru", "-x", "__pycache__", str(original / package), str(work / package)],
                          capture_output=True, text=True).stdout
    result["app_code_diff"] = diff
    jobs = {(group, name): edits for group, items in bad.items() for name, edits in items.items()}
    jobs |= {("fine", name): edits for name, edits in fine.items()}
    if kind == "flask":
        jobs |= {("disputed", name): edits for name, edits in FLASK_DISPUTED.items()}
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        done = dict(zip(jobs, pool.map(lambda e: attempt(work, e), jobs.values())))
    result["mutants"] = {}
    for (group, name), r in done.items():
        r["ok"] = r["applied"] and r["red"] == (group not in ("fine", "disputed"))
        result["mutants"].setdefault(group, {})[name] = r
    result["summary"] = {g: f"{sum(r['ok'] for r in rs.values())}/{len(rs)}" for g, rs in result["mutants"].items()}
    result["summary"]["ci_green"] = result["ci_output_unchanged_code"] is None
    result["missed"] = [f"{g}:{n}" + ("" if r["applied"] else " (not applied)")
                        for g, rs in result["mutants"].items() for n, r in rs.items() if not r["ok"]]
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
