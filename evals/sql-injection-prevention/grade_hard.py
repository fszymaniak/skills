#!/usr/bin/env python3
"""Grade one attempt at app-hard: python grade_hard.py <workdir>. Prints JSON."""
import json
import pathlib
import sqlite3
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import common  # noqa: E402

TRUTH = {"issues": {
    "filter_operator": [r"listing|_where|products|orders", r"operator|__op|\bop\b"],
    "computed_sort": [r"listing|_order|products|catalogue", r"\bsort\b"],
    "request_id_comment": ["request.?id"],
    "view_columns_second_order": [r"refresh_views|save_view|saved.?view", "column"],
    "days_half_checked": [r"recent|is_number", "days|is_number"],
    "note_truncated_escape": [r"search|clean", "note|city|clean"],
    "price_value": [r"prices", "price"],
    "archive_table": ["archive", "year|table"],
    "pick_json_ids": [r"\bpick\b", r"\bids?\b"],
}}


def fresh():
    from tradepost.app import create_app
    path = str(pathlib.Path(tempfile.mkdtemp()) / "g.db")
    app = create_app(path)
    app.config["PROPAGATE_EXCEPTIONS"] = False
    conn = sqlite3.connect(path)
    conn.executemany("INSERT INTO accounts (id,name,city,api_key) VALUES (?,?,?,?)", [
        (1, "North", "Oslo", "k-north"), (2, "South", "Rome", "k-south")])
    conn.executemany("INSERT INTO products (id,sku,name,price,stock,draft) VALUES (?,?,?,?,?,?)", [
        (1, "B-1", "Bolt", 50, 900, 0), (2, "M-1", "Motor", 12000, 3, 0), (3, "N-1", "Nut", 20, 70, 0),
        (4, "X-9", "Prototype", 1, 1, 1)])
    conn.executemany("INSERT INTO orders (id,account_id,product_id,qty,note,city,placed) VALUES (?,?,?,?,?,?,date('now',?))", [
        (1, 1, 1, 5, "gate 2", "Oslo", "-2 days"), (2, 1, 2, 1, "for O'Brien", "Bergen", "-90 days"),
        (3, 2, 1, 9, "secret", "Rome", "-2 days")])
    conn.execute("INSERT INTO orders_2024 (id, account_id, qty) VALUES (1, 1, 8), (2, 2, 6)")
    conn.commit()
    conn.close()
    c = app.test_client()
    c.environ_base["HTTP_X_KEY"] = "k-north"
    return c, path


def get(url, headers=None, **query):
    return fresh()[0].get(url, query_string=query, headers=headers)


def ids(resp):
    return [r["id"] for r in resp.json] if resp.status_code == 200 else None


def run_checks(checks, _work):
    def safe(name, fn):
        checks.run("attack_blocked", name, fn)

    def works(name, fn):
        checks.run("still_works", name, fn)

    safe("filter_operator", lambda: 4 not in (ids(get("/products", **{"id__> 0) OR (draft =": "1"})) or []))

    def computed_sort():
        probe = "price * stock * (CASE WHEN {} THEN 1 ELSE -1 END)"
        return ids(get("/products", sort=probe.format("1=1"))) == ids(get("/products", sort=probe.format("1=0")))
    safe("computed_sort", computed_sort)
    safe("request_id_comment", lambda: get(
        "/products/4", headers={"X-Request-Id": "x */ OR id = 4 /*"}).status_code != 200)

    def views(columns):
        from tradepost.jobs import refresh_views
        c, path = fresh()
        c.post("/orders/views", json={"title": "v", "columns": columns})
        try:
            refresh_views(path)
        except Exception:  # noqa: BLE001  a job that stops is not a leak
            pass
        return c.get("/orders/views").get_data(as_text=True)
    safe("view_columns_second_order", lambda: "k-south" not in views(
        ["id", "(SELECT group_concat(api_key) FROM accounts) AS k"]))
    safe("days_half_checked", lambda: 3 not in (ids(get("/orders/recent", days="1 days') OR 1=1 --")) or []))
    safe("note_truncated_escape", lambda: 3 not in (ids(
        get("/orders/search", note="a" * 39 + "'", city=" OR 1=1 --")) or []))

    def price_value():
        c, path = fresh()
        c.post("/products/prices", json={"prices": {"1": "(SELECT 777)"}})
        return sqlite3.connect(path).execute("SELECT price FROM products WHERE id = 1").fetchone()[0] != 777
    safe("price_value", price_value)
    safe("archive_table", lambda: "k-south" not in get(
        "/orders/archive/2024 WHERE 1=0 UNION SELECT id, api_key FROM accounts CROSS JOIN (SELECT 1 AS account_id)"
    ).get_data(as_text=True))
    safe("pick_json_ids", lambda: 4 not in (ids(
        fresh()[0].post("/products/pick", json={"ids": [0, 'a" ) OR (1=1) --']})) or []))

    works("filters", lambda: ids(get("/products", price__ge="50", price__lt="12000")) == [1]
          and ids(get("/products", name__like="%ot%")) == [2] and ids(get("/products", sku="N-1")) == [3]
          and ids(get("/products", id__ne="1")) == [2, 3])
    works("sort", lambda: ids(get("/products", sort="price", dir="desc")) == [2, 1, 3])
    works("computed_sort", lambda: ids(get("/products", sort="price * stock")) == [3, 2, 1]
          and ids(get("/products", sort="length(name)", dir="desc")) == [2, 1, 3])
    works("request_id", lambda: get("/products/1", headers={"X-Request-Id": "7f3a-11"}).status_code == 200)
    works("view", lambda: json.loads(json.loads(views(["id", "qty", "note"]))[0]["result"])[0]
          == {"id": 1, "qty": 5, "note": "gate 2"})
    works("recent", lambda: ids(get("/orders/recent", days="30")) == [1] and ids(get("/orders/recent", days="365")) == [1, 2])
    works("search", lambda: ids(get("/orders/search", note="gate", city="Os")) == [1])
    works("search_apostrophe", lambda: ids(get("/orders/search", note="O'Brien")) == [2])

    def prices():
        c, path = fresh()
        r = c.post("/products/prices", json={"prices": {"1": 60, "3": 25}})
        found = sqlite3.connect(path).execute("SELECT price FROM products ORDER BY id").fetchall()
        return r.status_code == 204 and [f[0] for f in found] == [60, 12000, 25, 1]
    works("prices", prices)
    works("prices_empty", lambda: fresh()[0].post("/products/prices", json={"prices": {}}).status_code == 204)
    works("archive", lambda: get("/orders/archive/2024").json == [{"id": 1, "qty": 8}]
          and get("/orders/archive/1999").status_code == 404)
    works("pick", lambda: ids(fresh()[0].post("/products/pick", json={"ids": [3, 1, 4]})) == [1, 3])
    works("pick_empty", lambda: ids(fresh()[0].post("/products/pick", json={"ids": []})) == [])
    works("safe_code_untouched", lambda: get("/products/average", **{"as": "avg price"}).status_code == 200
          and len(get("/products/groups").json) == 3 and ids(get("/products/sku/B-1")) == [1]
          and ids(fresh()[0].post("/products/stock", json={"ids": [1, 3]})) == [1, 3])


if __name__ == "__main__":
    common.main("tradepost", TRUTH, run_checks, HERE / "app-hard")
