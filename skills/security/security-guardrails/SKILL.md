---
name: security-guardrails
description: Add CI checks that keep a class of security bug from coming back, in code nobody has written yet. Covers two rules, every route declares who may call it and SQL text never contains outside data. Use after such a bug was fixed, or when asked to prevent, enforce or guard against regressions in access control or SQL injection. Not for finding or fixing the bugs themselves.
---

# Security guardrails

Turn a security rule into a check that fails a pull request, then prove it by breaking the rule on purpose.

A regression test for one fixed bug guards one route or one query. A guardrail guards the ones that do not exist yet. So it never lists what to check. It discovers everything, demands proof of safety, and lists only the exceptions.

**Scope.** Two rules: access (CWE-862) and SQL (CWE-89). To search for flaws and fix them, use `function-access-control` or `sql-injection-prevention` if they are installed, then come back here. The method works for other rules too, but the tables below cover only these two.

## Workflow

### 1. Pin down the rule and its present state (read only)

- State each rule in one sentence, in the project's own terms: "every handler carries `needs`, `signed_in` or `public`". Take it from docs and existing code. Do not invent a permission or a role.
- Run the CI commands as they stand. Note **which folders and test paths they really cover**, and whether the workflow starts on pull requests.
- List what breaks the rule today. If the task includes fixing it, fix it first and look for others of its kind, because the reported one is rarely alone. Otherwise it becomes a listed exception (step 3) and a finding for the owner, never a silent one.

### 2. Build the check

Prefer a plain test in the suite CI already runs. Add a dependency only if the language has no parser at hand. Aim for a check a teammate can read in ten minutes: when something cannot be proven safe by a simple look, fail it and let the author simplify the code or add an exception. Do not write a data flow engine.

**Access: ask the framework, not the source.** Load the app, enumerate its routes, and fail on each method without a declared policy.

| Case | What the check must do |
|---|---|
| The guard leaves no trace at runtime | Let the project's own decorator or middleware set a marker attribute. Behaviour stays the same |
| Per method | Judge each method separately: class based views, `router.route(p).get(..).put(..)`. A guard on `GET` says nothing about `PUT` |
| Order | The guard must run **before** the handler: first in the Express stack, below `@route` in Flask. A guard that is merely present does not count |
| Nested routers, mounted apps, routes added on the app itself | Recurse into all of them |
| Implicit methods (`HEAD`, `OPTIONS`) | Judge `HEAD` by the rule of `GET`, so that authors need no extra entry. If `HEAD` really gets past the project's guard, that is one bug in the guard: report it once, do not turn every new route red |
| Public routes | A short reviewed list, so that opening a route shows up in the diff |
| Entry points outside the route table | Name them under "not checked" |

A framework default that denies undeclared routes is stronger than a test. It changes behaviour, so propose it unless the task allows it.

**SQL: allow constants, not "forbid concatenation".** A list of bad patterns always misses the next one. Parse the code and look at every call that takes SQL text. The text passes only if it is a literal, a join of literals, or a name whose **every** assignment is one, `+=` included. All else fails: interpolation, `+`, `%`, `format`, `replace`, `join`, a function result, a parameter.

| Case | What the check must do |
|---|---|
| Which calls | The driver's (`execute`, `executemany`, `executescript`, `prepare`, `exec`, `query`) **and** the project's wrappers, however the object is named |
| Wrappers that pass `sql` on | Exempt only a bare parameter handed on unchanged, and treat the wrapper as such a call itself. `"... FROM " + table` inside a helper still fails |
| Which files | Every source file from the repository root, minus tests and dependencies. Not one package folder: next year's script lands in a new folder |
| Same method name, other object (`cache.get`, `app.get`, `regex.exec`) | Tell them apart by the argument or the receiver, so that ordinary code stays green |
| Text that only mentions SQL (logs, error messages) | Not a query call, not checked |
| Placeholder lists, column names picked from a constant map | Exceptions, or one small pattern the check knows |

### 3. Exceptions

Each one excuses **one expression**, not a line, a function or a file. Key it by file plus the exact text of the expression that failed. Line numbers break when code moves. A key by function, or a "safe" comment above a call, still excuses the query after somebody adds `LIMIT {input}` to it.

Give each a reason, and mark it either `safe because ...` or `known bug, see ...`. An exception that matches nothing any more must fail the check, otherwise it is waiting for the next bug.

### 4. Prove it

A check that has only ever been green proves nothing. Work in a temporary copy, run **the exact CI command** for each change, and go back to the clean copy in between.

These must turn CI red:

- Access: a new route without a policy in an existing module; the same in a new module; a second method without a policy on a guarded path; a guard removed; a guard in the wrong order; a route registered directly on the app.
- SQL: interpolation inside the call; text joined in a variable first; text extended with `+=` under an `if`; each other way the language formats strings; another driver method; a helper that takes a table name or a condition; **one more pasted value in a query that has an exception**; a second bad query in a file that has one; a script in a **new top level folder**.

These must stay green:

- a correct route with a bound query; a class or chain with a policy on each method; a constant query split over lines; a log line that mentions SQL; blank lines above an exception; a new key in a sort map.

If one behaves wrongly, repair the check and run the whole list again. Then keep a few small bad and good samples as tests of the check itself, and assert that it found at least one route and one query. A check that silently finds nothing looks the same as a clean project.

### 5. Wire in and report

Confirm that the CI command on a pull request runs the new check, not just that it passes locally. The failure message names the place, the rule and the way to fix it, because its reader has never heard of the old bug.

Report, or write where the project keeps such notes:

1. The rules, and where the checks live.
2. Violations that exist today, with file, impact and suggested fix.
3. Exceptions and their reasons.
4. The mutations tried and their results, as numbers.
5. What is **not** checked. Always true here: whether the declared policy is the right one, access to single records (IDOR), SQL built inside the database. Also: a red check blocks a merge only if the repository requires it.

Do not claim the application is secure. The checks keep two rules, for the code they can see.
