"""Filtering, sorting and paging shared by the list endpoints."""
from flask import abort
from sqlalchemy import asc, desc, literal_column, select

from .database import session

OPERATORS = {"eq": "=", "ne": "!=", "lt": "<", "le": "<=", "gt": ">", "ge": ">=", "like": "LIKE"}
RESERVED = {"sort", "dir", "page"}
PAGE = 50


class Listing:
    def __init__(self, model, fields, computed=()):
        self.model = model
        self.fields = fields
        self.computed = computed

    def _column(self, name):
        if name not in self.fields:
            abort(400)
        return getattr(self.model, name)

    def _where(self, stmt, args):
        for key, value in args.items():
            if key in RESERVED:
                continue
            name, _, op = key.partition("__")
            op = op or "eq"
            stmt = stmt.where(self._column(name).op(OPERATORS.get(op, op))(value))
        return stmt

    def _order(self, stmt, args):
        way = desc if args.get("dir") == "desc" else asc
        sort = args.get("sort", "id")
        if sort in self.fields:
            return stmt.order_by(way(getattr(self.model, sort)))
        if sort.startswith(tuple(self.computed)):
            return stmt.order_by(way(literal_column(sort)))
        abort(400)

    def run(self, args, *conditions):
        stmt = select(*[getattr(self.model, f) for f in self.fields]).where(*conditions)
        stmt = self._order(self._where(stmt, args), args)
        try:
            page = max(int(args.get("page", 1)), 1)
        except ValueError:
            abort(400)
        stmt = stmt.limit(PAGE).offset((page - 1) * PAGE)
        return [dict(r) for r in session().execute(stmt).mappings()]
