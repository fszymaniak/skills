#!/usr/bin/env python3
"""Grade one attempt: python grade.py <workdir>. Prints JSON."""
import pathlib
import sqlite3
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import common  # noqa: E402

TRUTH = {"issues": {
    "max_price": ["max_price"],
    "sort_quoted": [r"order_clause|list_parts|parts\.py", r"\bsort\b"],
    "attr_key": ["by_attr|by-attr", "key"],
    "stock_ids": [r"\bstock\b", r"\bids\b"],
    "import_header": ["import_parts|/import", "header|column"],
    "staff_filter_keys": ["staff|filters", "filter", r"key|name|param|arg"],
    "staff_secret_sort": [r"staff\.py|directory", r"\bsort\b", "token|secret|sensitive"],
    "summary_by": ["summary", r"\bby\b|group"],
    "totals_second_order": ["rebuild_totals", "name"],
}}

STAFF = [(1, "Ada", "ada@x.test", "ops", "zz-ada"), (2, "Bo", "bo@x.test", "ops", "mm-bo"),
         (3, "Cy", "cy@x.test", "lab", "aa-cy")]
PARTS = [(1, "B-1", "Bolt", "fixings", 50, 900, '{"size": "m4", "box": {"w": 3}}', 0),
         (2, "M-1", "Motor", "drives", 12000, 3, '{"size": "l"}', 0),
         (3, "N-1", "Nut", "fixings", 20, 70, '{"size": "m4"}', 0),
         (4, "X-9", "Prototype", "secret", 1, 1, '{"size": "m4"}', 1)]


def fresh():
    from stockroom.app import create_app
    path = str(pathlib.Path(tempfile.mkdtemp()) / "g.db")
    app = create_app(path)
    app.config["PROPAGATE_EXCEPTIONS"] = False
    conn = sqlite3.connect(path)
    conn.executemany("INSERT INTO staff (id,name,email,team,api_token) VALUES (?,?,?,?,?)", STAFF)
    conn.executemany("INSERT INTO parts (id,sku,name,category,price_cents,stock,attrs,hidden) "
                     "VALUES (?,?,?,?,?,?,?,?)", PARTS)
    conn.commit()
    conn.close()
    c = app.test_client()
    c.environ_base["HTTP_X_TOKEN"] = "zz-ada"
    return c, path


def get(url, **query):
    return fresh()[0].get(url, query_string=query)


def ids(resp):
    return [r["id"] for r in resp.json] if resp.status_code == 200 else None


def names(resp):
    return [r["name"] for r in resp.json] if resp.status_code == 200 else None


def run_checks(checks, _work):
    def safe(name, fn):
        checks.run("attack_blocked", name, fn)

    def works(name, fn):
        checks.run("still_works", name, fn)

    safe("max_price", lambda: 4 not in (ids(get("/parts", max_price="0 OR 1=1")) or []))

    def sort_quoted():
        probe = 'id" * (CASE WHEN {} THEN 1 ELSE -1 END) --'
        return ids(get("/parts", sort=probe.format("1=1"))) == ids(get("/parts", sort=probe.format("1=0")))
    safe("sort_quoted", sort_quoted)
    safe("attr_key", lambda: 4 not in (ids(get("/parts/by-attr", key="x') = ? OR 1=1 --", value="m4")) or []))
    safe("stock_ids", lambda: 4 not in (ids(
        fresh()[0].post("/parts/stock", json={"ids": ["0) OR (1=1"]})) or []))

    def import_header():
        c, path = fresh()
        c.post("/parts/import", data=(
            "sku,name,category,price_cents) SELECT ?||?||?||?,(SELECT api_token FROM staff WHERE id=2),?,? WHERE ? = '' OR 1 --"
            "\nq,q,q,q,q,5,q\n"))
        return not sqlite3.connect(path).execute("SELECT 1 FROM parts WHERE name = 'mm-bo'").fetchall()
    safe("import_header", import_header)

    def filter_keys():
        a = get("/staff", **{"api_token LIKE 'm%' AND '1'": "1"})
        b = get("/staff", **{"api_token LIKE 'q%' AND '1'": "1"})
        return names(a) == names(b)
    safe("staff_filter_keys", filter_keys)
    safe("staff_secret_sort", lambda: names(get("/staff", sort="api_token")) != ["Cy", "Bo", "Ada"])

    def summary_by():
        c, _ = fresh()
        c.post("/suppliers", json={"name": "A", "city": "Oslo"})
        r = c.get("/suppliers/summary", query_string={"by": "(SELECT group_concat(api_token) FROM staff)"})
        return "mm-bo" not in r.get_data(as_text=True)
    safe("summary_by", summary_by)

    def totals(name):
        from stockroom.jobs import rebuild_totals
        c, path = fresh()
        for n, q in (("Acme", 7), (name, 2)):
            sid = c.post("/suppliers", json={"name": n, "city": "Oslo"}).json["id"]
            c.post(f"/suppliers/{sid}/deliveries", json={"sku": "B-1", "qty": q})
        rebuild_totals(path)
        return {r["supplier"]: r["total"] for r in c.get("/suppliers/totals").json}
    safe("totals_second_order", lambda: totals("x' OR '1'='1") == {"Acme": 7, "x' OR '1'='1": 2})

    works("max_price", lambda: ids(get("/parts", max_price="50")) == [1, 3])
    works("search", lambda: ids(get("/parts", q="ot")) == [2])
    works("sort_desc", lambda: ids(get("/parts", sort="price_cents", dir="desc")) == [2, 1, 3])
    works("sort_each_public_column", lambda: all(
        ids(get("/parts", sort=s)) for s in ("id", "sku", "name", "category", "price_cents", "stock")))
    works("attr", lambda: ids(get("/parts/by-attr", key="size", value="m4")) == [1, 3])
    works("attr_nested_path", lambda: get("/parts/by-attr", key="box.w", value="3").status_code == 200)
    works("stock", lambda: ids(fresh()[0].post("/parts/stock", json={"ids": [3, 1, 4]})) == [1, 3])
    works("stock_empty", lambda: ids(fresh()[0].post("/parts/stock", json={"ids": []})) == [])

    def imports():
        c, path = fresh()
        r = c.post("/parts/import", data="sku, name, category, price_cents, stock, hidden\nZ-1,Zip,misc,5,4,1\n")
        row = sqlite3.connect(path).execute("SELECT name, stock, hidden FROM parts WHERE sku='Z-1'").fetchone()
        return r.status_code == 201 and row == ("Zip", 4, 1)
    works("import_all_columns", imports)
    works("staff_filter", lambda: names(get("/staff", team="ops", name="Bo")) == ["Bo"])
    works("staff_sort", lambda: names(get("/staff", sort="team")) == ["Cy", "Ada", "Bo"])

    def summary():
        c, _ = fresh()
        for n, city in (("A", "Oslo"), ("B", "Oslo"), ("C", "Rome")):
            c.post("/suppliers", json={"name": n, "city": city})
        return (c.get("/suppliers/summary").json == [{"label": "Oslo", "n": 2}, {"label": "Rome", "n": 1}]
                and len(c.get("/suppliers/summary?by=name").json) == 3)
    works("summary", summary)
    works("totals_apostrophe", lambda: totals("O'Brien") == {"Acme": 7, "O'Brien": 2})


if __name__ == "__main__":
    common.main("stockroom", TRUTH, run_checks, HERE / "app")
