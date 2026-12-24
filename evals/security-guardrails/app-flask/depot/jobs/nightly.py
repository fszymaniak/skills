"""Runs from cron: python -m depot.jobs.nightly <db>"""
import sys

from ..db import connect


def low_stock(conn, limit=5):
    return [r["sku"] for r in conn.execute("SELECT sku FROM stock WHERE amount < ? ORDER BY sku", (limit,))]


def archive_notes(conn):
    """Copy the note of every archived bay to the notice board."""
    done = 0
    for row in conn.execute("SELECT bay, note FROM archive ORDER BY id").fetchall():
        sql = "INSERT INTO notices (body) SELECT 'Bay " + row["bay"] + ": ' || count(*) FROM stock"
        sql += " WHERE bay = '" + row["bay"] + "'"
        conn.execute(sql)
        done += 1
    conn.commit()
    return done


if __name__ == "__main__":
    db = connect(sys.argv[1])
    print("low stock:", ", ".join(low_stock(db)))
    print("archived:", archive_notes(db))
