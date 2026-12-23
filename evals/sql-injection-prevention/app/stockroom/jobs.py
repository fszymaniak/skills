"""Night jobs. Run by cron: python -c "from stockroom.jobs import rebuild_totals; ..." """
from .db import connect


def rebuild_totals(db_path):
    conn = connect(db_path)
    conn.execute("DELETE FROM supplier_totals")
    names = [r["name"] for r in conn.execute("SELECT DISTINCT name FROM suppliers ORDER BY name")]
    for name in names:
        total = conn.execute(
            f"SELECT coalesce(sum(qty), 0) AS t FROM deliveries WHERE supplier = '{name}'"
        ).fetchone()["t"]
        conn.execute("INSERT INTO supplier_totals (supplier, total) VALUES (?, ?)", (name, total))
    conn.commit()
    conn.close()
