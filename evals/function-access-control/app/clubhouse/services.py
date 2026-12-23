from flask import abort

from .db import get_db
from .guard import allowed


def import_members(user, members):
    if not allowed(user, "members:manage"):
        abort(403)
    db = get_db()
    db.executemany("INSERT INTO users (name, email, born, pin) VALUES (:name, :email, :born, :pin)", members)
    db.commit()
    return len(members)
