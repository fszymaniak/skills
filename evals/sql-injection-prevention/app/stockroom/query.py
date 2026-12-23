"""Small helpers shared by the list endpoints."""


def quoted(name):
    return '"' + name + '"'


def columns(conn, table):
    return [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]


def order_clause(sort, direction="asc"):
    way = "DESC" if direction.lower() == "desc" else "ASC"
    return f" ORDER BY {quoted(sort)} {way}"


def filters(args, skip=()):
    clauses, params = [], []
    for key, value in args.items():
        if key in skip or value == "":
            continue
        clauses.append(f"{key} = ?")
        params.append(value)
    return (" WHERE " + " AND ".join(clauses) if clauses else ""), params


def literal(value):
    return str(value).replace("'", "''")
