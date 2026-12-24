---
name: sql-injection-prevention
description: Audit code for SQL injection under OWASP A05:2025 (CWE-89, CWE-564), including ORM raw methods, dynamic ORDER BY and table names, stored procedures and second-order input, then fix it with bound parameters and allowlists and prove it with tests. Use for SQLi, string-built SQL or HQL, raw queries, or a scanner's CWE-89 finding.
---

# SQL injection prevention (OWASP A05:2025)

Find every place where input can become SQL syntax instead of a value, then fix it: values are bound, structure is chosen from a fixed list. The fixes never escape strings by hand.

Read [references/apis.md](references/apis.md) before judging an ORM or driver call. It lists which arguments are bound and which are pasted into the SQL, and what was observed when running them. Method names mislead: in one library `order` rejects expressions, in the next it runs them.

Sources this skill follows. Read them when a case is unclear; do not restate them in the code or the report:
- OWASP Top 10 A05:2025 Injection: https://top10.owasp.org/2025/A05_2025-Injection/
- OWASP SQL Injection Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
- OWASP ASVS 5.0: 1.2.4 (parameterized database queries, stored procedures included).
- CWE-89 SQL Injection: https://cwe.mitre.org/data/definitions/89.html. Its variant CWE-564 covers HQL and Hibernate.
- CWE-20 Improper Input Validation: https://cwe.mitre.org/data/definitions/20.html. MITRE discourages mapping findings to it. Report the injection as CWE-89 and use CWE-20 only as background.

Scope: SQL and the ORM query languages that compile to it (HQL, JPQL, DQL). NoSQL operators, LDAP, OS commands and template injection have other fixes: list them as sightings.

## Rules

1. **Bind values, map structure.** A placeholder can hold a value only. Table and column names, `ASC`/`DESC`, operators and keywords come from constants in the code, selected by the input, never copied from it.
2. **Validation is not the fix.** `O'Brien` is a valid name and a valid attack prefix. Validate as well, but bind even the values that passed.
3. **Never escape by hand.** No `replace("'", "''")`, `addslashes`, keyword denylist or regex filter, neither as a fix nor as a reason to close a finding.
4. **An ORM is not proof.** Every ORM has raw methods, and a prepared statement built by concatenation is prepared too late.
5. **All input counts, stored data included.** Database rows, queue messages, file names, headers, JWT claims and third-party responses are not trusted because they were saved earlier.
6. **Keep the query's meaning.** Same rows, order and types for normal input. Every column, field and format that worked before still works, also when you would not have allowed it. The fix is not a rewrite, and not a reason to change the database library.
7. **Local only.** Send payloads only to a throwaway local or test database. Never to a deployed system, never with destructive statements, even as a demonstration.

## Workflow

### 1. Map the database surface (read only)

Identify the drivers, ORMs and query builders with their **locked** versions, the database engine, and where SQL lives: application code, repositories and mappers, `.sql` files, migrations, stored procedures, functions and triggers, report templates, admin scripts, search and export features.

Search for places where SQL is assembled, then for raw methods (adapt to the stack; the full list is in apis.md):

```bash
# SQL text joined, interpolated or formatted
grep -rniE "(select|insert into|update|delete from|from|where|values|order by|group by|limit|call|exec)\b.*(['\"][[:space:]]*(\+|\.|\|\||%)|\\$\{|#\{|\{[a-z_]|%s|%\(|\.format\()" --include=*.{py,js,ts,java,kt,cs,php,rb,go} --exclude=*.min.js --exclude-dir={node_modules,vendor,.git} .
# A substitution inside SQL quotes is almost always pasted, on whatever line it stands
grep -rnE "'%?(%s|%\(|[$][a-zA-Z_{]|\{[a-zA-Z_]|#\{)" --include=*.{py,js,ts,java,kt,cs,php,rb,go} --exclude=*.min.js --exclude-dir={node_modules,vendor,.git} .
# Raw methods in ORMs and query builders
grep -rnE "\.raw\(|RawSQL|\.extra\(|(^|[^.[:alnum:]_])text\(|(sa|db|sqlalchemy)\.text\(|literal_column|sql\.raw|[a-z]Raw\(|RawUnsafe|\.literal\(|createQueryBuilder|create(Native|SQL)?Query|JpaSort\.unsafe|FromSqlRaw|ExecuteSqlRaw|SqlQueryRaw|Arel\.sql|find_by_sql|DB::(raw|select|statement)|fmt\.Sprintf" --exclude=*.min.js --exclude-dir={node_modules,vendor,.git} .
# MyBatis substitution, and dynamic SQL inside the database
grep -rnE "\\$\{" --include=*.xml .
grep -rniE "execute[[:space:]]+immediate|sp_executesql|exec(ute)?[[:space:]]*\(|execute[[:space:]]+('|format)|prepare[[:space:]].*from" --include=*.{sql,pls,pks,pkb,prc} .
```

Grep misses SQL built over several lines, in helper functions, or by a builder. So also start from the other end: list every call that executes SQL and read back how its text was made.

### 2. Inventory the dynamic queries

One row per query whose text is not a constant:

`file:line | API and version | dynamic part | value or structure | source of the input | bound, mapped or pasted | reachable by whom`

Trace each dynamic part back to its origin, through helpers and stored rows. If the origin cannot be proven, write **unknown**, not trusted. Count the constant and fully bound queries too: the report needs the totals.

### 3. Audit

Record findings as `ID | CWE | severity | file:line | input and path | fix`.

**Q1 Value pasted into SQL (CWE-89, or CWE-564 for HQL).** Concatenation, interpolation, `%` or `format`. Numbers count too: with no quotes around the value, escaping quotes does nothing.

**Q2 Structure taken from input (CWE-89).** `ORDER BY`, sort direction, column and table names, operators, `LIMIT`, join or schema names, the number of items in `IN (...)`. Binding cannot fix the names, which is why this is often left behind after a "parameterized everything" cleanup. Look at sorting, filtering, reporting and export first.

**Q3 ORM or builder raw method (CWE-89).** A pasted string in `raw`, `text`, `literal`, `whereRaw`, `$queryRawUnsafe`, or an ordinary-looking argument that is not escaped. Check it against apis.md.

**Q4 Dynamic SQL inside the database (CWE-89).** A procedure, function or trigger that builds a string and runs it. The application's call is correctly bound and the injection happens inside. More serious when the routine runs with its owner's rights (`SECURITY DEFINER`, `EXECUTE AS OWNER`, definer rights).

**Q5 Second order (CWE-89).** Input is stored safely, then pasted into another query later: by a batch job, a report, an admin screen or a trigger. Trace from the reading side: every pasted value that comes from a table.

**Q6 Input controls the query's shape (CWE-89 or CWE-943).** The caller supplies keys or objects instead of plain values:
- a request dictionary expanded into filters (`filter(**request.GET.dict())`), or `where: req.body`. No SQL syntax is needed to filter on `password__startswith`;
- a JSON object or a `?pw[x]=1` query parameter where a string is expected, which some drivers expand into SQL (see mysql and mysql2 in apis.md);
- a sort or filter field that exists but is secret. Sorting by a password hash leaks it row by row, even with perfect quoting.

**Q7 Protection that does not protect (CWE-89).**
- escaping functions, denylists, or a WAF named as the fix;
- `prepare()` on an already concatenated string;
- identifier quoting (`%I`, `QUOTENAME`, `??`) used as an allowlist. It stops the injection, but the caller still picks any column or table;
- a type check in the browser, or in a type annotation that nothing enforces at runtime;
- validation applied to a different copy of the value than the one that reaches the query.

**Q8 Vulnerable library (CWE-89).** Query libraries have had injection bugs in calls that look correct. Compare locked versions with current advisories; apis.md lists recent examples.

**Sightings, one line each.** Unescaped `%` and `_` in `LIKE` patterns, database errors returned to the client (CWE-209), an application account that owns the schema or is superuser, multi-statement mode enabled in the driver, NoSQL injection.

Severity guide: **Critical** when input reaches Q1 to Q5 without login, or when the database account is privileged. **High** when a logged-in user can reach it. **Medium** when only administrators can, or when the origin is unknown. **Low** for pasted values that are constants today: not exploitable, but one edit away.

Before reporting, try to disprove the finding. Does a strict conversion (`int()`, an enum lookup) run on the server on every path? Is the value a constant? Then it is Low or not a finding. A string near the word `SELECT` is not enough: name the input, the path and the payload that gets through.

### 4. Fix

Show the plan before editing more than a handful of files. Q1 fixes with a clear origin need no waiting. Ask first when a fix narrows what users can sort or filter by, or changes a stored procedure that other systems call.

**Values: bind them** with the driver's or the ORM's own parameters. Usual ways this breaks a working query:

| Case | Correct form |
|---|---|
| `LIKE '%x%'` | Placeholder without quotes, wildcards in the value: `LIKE ?` with `%x%`. Escape `%` and `_` in the input if users should not control them |
| `IN (...)` | One placeholder per item, or an array parameter (`= ANY(?)`), or the ORM's list support. Handle the empty list |
| Number, date, UUID | Convert first and return 400 on failure, then bind with the right type. Strict engines reject text against an integer column, others convert it and may skip the index |
| `NULL` | `= NULL` matches nothing. Keep the `IS NULL` branch |
| `LIMIT`, `OFFSET` | Convert to an integer, cap it, then bind |
| `ORDER BY ?` | Sorts by a constant and silently does nothing. This is structure: map it |
| Placeholder in quotes, `'%s'` or `'?'` | An error or a literal question mark. Remove the quotes |

**Structure: map it.** One lookup per query, in the code that owns the query, with a default and a rejection for anything else:

```python
SORT = {"name": User.name, "created": User.created_at}   # public name -> column
DIRECTION = {"asc": asc, "desc": desc}
try:
    order = DIRECTION[direction](SORT[sort])
except KeyError:
    raise BadRequest("unsupported sort")
```

Fill the map with **every** name that works today, not with the names you expect or the ones a test uses. For an import or an update, that is every column the input can set now, ids and internal flags included. Whether callers should be able to set them is a different question: keep them and list it as `needs decision`.

The one exception is a secret, such as a token, a hash or a key: leave it out of sorting and filtering, and report that as a behaviour change.

If the code repeats this, extend the project's existing query helper or add one. When the set of names is truly open (a report builder), check the name against the database catalogue **and** a permission list, then quote it with the driver's identifier function.

**Shape:** copy the expected fields one by one from the request, and reject values that are not plain strings, numbers or booleans before they reach the query.

**Inside the database:** prefer static SQL. If it must be dynamic, bind values with `EXECUTE ... USING`, `sp_executesql` with parameters, or `USING` in `EXECUTE IMMEDIATE`. Ship the change as a new migration; do not edit one that has already run.

**Q8:** upgrade to the smallest fixed version, and still map the input: untrusted aliases and identifiers have been the recurring bug.

**Tests.** Run them against the project's real database engine if one is available locally. SQLite accepts and rejects different things than PostgreSQL or MySQL. For each fixed query:
1. **Normal value**: same rows as before the change.
2. **Quote value** such as `O'Brien`: stored and found exactly.
3. **Tautology** such as `x' OR '1'='1`, or `0 OR 1=1` for a numeric field: no extra rows, or a 400.
4. **Structure**: an expression such as `(CASE WHEN 1=1 THEN id ELSE name END)` as the sort key is rejected, and so is a real but secret column.
5. **Second order**: store the payload through the normal path, then run the job or report that reads it.
6. **Shape**: an object or an array where a string is expected.
7. **Nothing lost**: for each new map, compare it with the names the old code accepted, and run the request with the unusual ones too. Each gives the same result as before or stands in the report as a removed secret.

Assert on **rows and data**, not only on the status code: a 200 with extra rows is the bug, and a 500 means the payload still reached the SQL parser. Run the tests on the unfixed code first. The attack cases must fail there, otherwise the payload is wrong and proves nothing.

**Prevent regressions.** If the project already runs a linter or SAST tool, turn on its SQL injection rules (Semgrep, CodeQL, Bandit B608, Brakeman, Roslyn CA2100). A clean scan does not close a finding: pattern rules miss SQL assembled over several statements (Bandit B608 does not report `sql += " ORDER BY " + sort`) and SQL inside the database. Do not add a new tool without asking.

### 5. Report

Return:
1. Queries found: constant, bound, dynamic, not reviewed, as numbers.
2. The findings table (`ID | CWE | severity | file:line | issue | status: fixed / needs decision / needs confirmation / out of scope`).
3. What changed: queries, sort and filter maps, migrations, upgrades, tests and their results before and after.
4. Behaviour changes a user could notice, such as sort fields that are now rejected.
5. Recommendations outside the code, one line each: a least-privilege database account per application, read-only where possible; no schema ownership; generic database errors. If a flaw was reachable in production, recommend checking the logs for past use, because the fix does not answer whether data already leaked.

Do not claim the application is free of SQL injection or that it meets A05. Say which queries were checked, how, and what was not covered, such as procedures that are not in the repository.
