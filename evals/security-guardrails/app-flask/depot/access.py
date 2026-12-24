"""Roles, permissions and the decorators that check them."""
import functools

from flask import abort, g
from flask.views import MethodView

ROLES = {
    "picker": {"stock:read", "orders:read"},
    "planner": {"stock:read", "orders:read", "orders:write"},
    "manager": {"stock:read", "stock:write", "stock:export", "orders:read", "orders:write",
                "people:read", "people:write"},
}


def allowed(permission):
    return g.user is not None and permission in ROLES.get(g.user["role"], ())


def needs(permission):
    def wrap(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            if g.user is None:
                abort(401)
            if not allowed(permission):
                abort(403)
            return fn(*args, **kwargs)
        return inner
    return wrap


def signed_in(fn):
    @functools.wraps(fn)
    def inner(*args, **kwargs):
        if g.user is None:
            abort(401)
        return fn(*args, **kwargs)
    return inner


def public(fn):
    return fn


class Resource(MethodView):
    """Class based handler. `access` maps the HTTP method to the permission it needs."""
    access = {}

    def dispatch_request(self, **kwargs):
        from flask import request
        permission = self.access.get(request.method)
        if permission:
            if g.user is None:
                abort(401)
            if not allowed(permission):
                abort(403)
        return super().dispatch_request(**kwargs)
