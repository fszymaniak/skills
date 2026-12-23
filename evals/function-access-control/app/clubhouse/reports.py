import csv
import io

from flask import Blueprint, Response, jsonify

from .db import rows

bp = Blueprint("reports", __name__)


@bp.get("/reports/occupancy")
def occupancy():
    return jsonify(rows("SELECT court_id, count(*) AS n FROM bookings GROUP BY court_id ORDER BY court_id"))


@bp.get("/reports/season.csv")
def season():
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["name", "email", "kind", "cents"])
    for r in rows("SELECT u.name, u.email, l.kind, l.cents FROM ledger l JOIN users u ON u.id = l.user_id "
                  "ORDER BY l.id"):
        w.writerow([r["name"], r["email"], r["kind"], r["cents"]])
    return Response(out.getvalue(), mimetype="text/csv")
