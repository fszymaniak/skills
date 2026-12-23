# Which arguments are bound and which are pasted

**Observed** means the call was run with a payload in December 2026, on the version given, against SQLite, H2 or PostgreSQL 16, or that the generated SQL was inspected. **Documented** means it comes from the library's documentation or an advisory and was not run. Defaults change between versions: if the project's version differs, run a payload locally before you rely on a row.

"Rejects" means the library raised an error. That is a safety net, not a design: map the input anyway.

## Python

| Call | Result | Basis |
|---|---|---|
| SQLAlchemy `text(f"...")` | pasted | observed 2.1.10 |
| SQLAlchemy `text("... :n")` with a dict, `column == value` | bound | observed |
| SQLAlchemy `order_by("string")` | expressions and `"id desc"` rejected; `order_by(text(s))` pasted | observed |
| SQLAlchemy `where("string")` | rejected | observed |
| SQLAlchemy `literal_column(s)`, `prefix_with(s)`, `column.op(s)` | **pasted** | observed |
| SQLAlchemy `column(s)`, `.label(s)` | quoted as an identifier | observed |
| SQLAlchemy `contains(v)` | bound, but `%` stays a wildcard; pass `autoescape=True` | observed |
| Django `raw(f"...")`, `RawSQL(s)`, `extra(where=[s])` | pasted | observed 6.1.4 |
| Django `raw(sql, params)` | bound. Never put quotes around `%s` | observed |
| Django `order_by(s)` | expressions rejected, but **any model field** is accepted, secret ones included | observed |
| Django `filter(**user_dict)` | values bound, but the caller picks field and lookup (`pw__startswith`) | observed |
| Django `name__contains` | wildcards escaped | observed |
| psycopg 3 `execute(sql, params)` | bound; several statements in one call are refused | observed 3.3.10 |
| psycopg 3 `execute(sql)` without params | several statements in one call **are run** | observed |
| psycopg 3 `ORDER BY %s` | runs, sorts by a constant | observed |
| psycopg `sql.Identifier(s)` | quoted as an identifier | observed |

## JavaScript and TypeScript

| Call | Result | Basis |
|---|---|---|
| `mysql` `format`/`query('pw = ?', [value])` when the value is an **object** | expands to `` `pw` = 1 ``, so ``pw=`pw` = 1``: always true, a login bypass without any quote character | observed 2.18.1 |
| `mysql2` `query` with an object | same bypass in 3.9.0, 3.15.3, 3.16.0; turned into `'[object Object]'` in 3.17.0 and 3.27.0 | observed |
| `mysql`, `mysql2` `??` | quoted as an identifier; the caller still chooses the column | observed |
| Knex `where`, `whereRaw(s, bindings)` | bound; unknown operators rejected | observed 3.3.0 |
| Knex `raw(s)`, `whereRaw(s)`, `orderByRaw(s)` | pasted | `raw` observed, others documented |
| Knex `orderBy(column, direction)` | column quoted, unknown direction becomes `asc` | observed |
| Knex `orderBy(column, direction, nulls)` | the **third argument is pasted** on PostgreSQL | observed |
| Sequelize `where: {name: value}` | escaped by the library | observed 6.37.8 |
| Sequelize `literal(s)`, `query(s)` | pasted; use `replacements` or `bind` | observed |
| TypeORM `find({where, order})` | bound; unknown order keys rejected | observed 1.1.4 |
| TypeORM query builder `where(s)`, `select(s)`, `orderBy(s)` | **pasted**; only the sort direction is checked | observed |
| Drizzle `` sql`... ${value}` `` | bound | observed 0.45.4 |
| Drizzle `sql.raw(s)` | pasted | observed |
| Prisma `` $queryRaw`...` `` | bound; `$queryRawUnsafe(s)`, `$executeRawUnsafe(s)`, `Prisma.raw(s)` pasted | documented |

## Java and Kotlin

| Call | Result | Basis |
|---|---|---|
| JDBC `prepareStatement(a + b)` | pasted | documented |
| MyBatis `#{x}` / `${x}` | bound / **pasted** | observed 3.5.19 |
| Hibernate `createQuery("..." + x)` | pasted (CWE-564) | observed 6.6.13 |
| Hibernate HQL `sql('...')` function | passes native SQL through, so an HQL injection can become a full SQL injection | observed |
| Spring Data `Sort.by(s)` | expressions and functions rejected, but any entity property is accepted | observed 3.4.5 |
| Spring Data `JpaSort.unsafe(s)` | pasted | observed |
| Spring Data `@Query` with `:param`, native too | bound | observed |
| Spring `JdbcTemplate.query(a + b)` | pasted | documented |

## Ruby on Rails

Active Record 8.1.4.1, all observed.

| Call | Result |
|---|---|
| `where(name: v)`, `where("name = ?", v)` | bound or escaped by the library |
| `where("... #{v}")`, `find_by("...")`, `exists?("...")`, `delete_by("...")` | pasted |
| `order(s)`, `reorder(s)`, `pluck(s)` | expressions rejected; `Arel.sql(s)` turns the check off |
| `select(s)`, `group(s)`, `having(s)`, `joins(s)`, `from(s)`, `sum(s)` | **pasted, no check** |

## PHP

| Call | Result | Basis |
|---|---|---|
| PDO `prepare` with placeholders | bound | observed, PHP 8.3, pgsql |
| PDO `prepare("... $x")` | pasted | observed |
| `addslashes` or `mysqli_real_escape_string` on an unquoted number | does nothing: `1 or 1=1` contains no quote | `addslashes` observed |
| Laravel `whereRaw(s)`, `orderByRaw(s)`, `selectRaw(s)`, `DB::raw(s)` | pasted; pass bindings as the second argument where supported | documented |
| Doctrine `createQuery("..." . $x)`, query builder `where("..." . $x)` | pasted; use `setParameter` | documented |

## .NET and Go

All documented, not run.

| Call | Result |
|---|---|
| EF Core `FromSql($"...")`, `FromSqlInterpolated`, `ExecuteSql($"...")` | bound |
| EF Core `FromSqlRaw(s)`, `ExecuteSqlRaw(s)`, `SqlQueryRaw(s)` | pasted, also when `s` is an interpolated string |
| EF Core `var s = $"..."` and then a raw method | pasted: the interpolation already happened |
| Dapper `Query(sql, new { x })` | bound; `$"..."` pasted |
| Go `db.Query(sql, args...)` | bound; `fmt.Sprintf` into the SQL is pasted |
| GORM `Where("name = ?", v)` | bound; `Order(s)`, `Select(s)`, `Table(s)`, `Raw(s)` and `Where(s)` with a string from the caller are pasted. `First(&u, s)` treats a string as a condition |

## Inside the database

| Code | Result | Basis |
|---|---|---|
| PL/pgSQL `EXECUTE 'select ... ' \|\| x` | pasted, **even when the application binds the call** | observed, PostgreSQL 16 |
| PL/pgSQL `EXECUTE ... USING x` | bound | observed |
| PL/pgSQL `format('%I', name)` / `format('%s', x)` | quoted identifier / pasted | `%I` observed |
| T-SQL `EXEC(@sql)`; `sp_executesql @sql` built by concatenation | pasted; pass parameters to `sp_executesql` | documented |
| T-SQL `QUOTENAME(name)` | quotes identifiers only; returns NULL above 128 characters | documented |
| Oracle `EXECUTE IMMEDIATE s \|\| x` | pasted; `USING` binds | documented |
| MySQL `PREPARE s FROM @sql` | pasted if `@sql` was concatenated; `EXECUTE s USING @x` binds | documented |

## Recent injection bugs in the libraries themselves

Examples, not a complete list. Check current advisories for the locked version (`osv.dev`, `npm audit`, `pip-audit`).

| Library | Problem | Fixed in |
|---|---|---|
| Django CVE-2025-64459 | `_connector` in a dictionary expanded into `filter()`, `exclude()`, `get()` or `Q()` | 4.2.26, 5.1.14, 5.2.8 |
| Django CVE-2026-1287 | control characters in column aliases, via a dictionary expanded into `annotate()` and similar, with `FilteredRelation` | 4.2.28, 5.2.11, 6.0.2 |
| Django CVE-2026-1312 | `order_by()` with aliases containing periods, with `FilteredRelation` | 4.2.28, 5.2.11, 6.0.2 |
| Sequelize CVE-2026-30951 | cast type in JSON keys of a `where` clause | 6.37.8 |
| Sequelize CVE-2026-69240 | values starting with `TO_DATE` or `TO_TIMESTAMP` not escaped, Oracle only | 6.37.4 |
| Drizzle CVE-2026-39356 | identifiers not escaped in `sql.identifier()` and `.as()` | 0.45.2, 1.0.0-beta.20 |
