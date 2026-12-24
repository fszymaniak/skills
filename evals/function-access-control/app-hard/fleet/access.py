"""Roles, permissions and the helpers that check them."""
import functools

from flask import abort, g, jsonify, request
from flask.views import MethodView

GRANTS = {
    "renter": ["bookings:own", "invoices:read"],
    "agent": ["bookings:"],
    "mechanic": ["service:"],
    "finance": ["invoices:", "reports:"],
    "manager": ["bookings:", "service:", "invoices:", "reports:", "vehicles:", "tariffs:", "ops:"],
}


def can(user, permission):
    """A grant that ends with a colon covers the whole area."""
    return any(permission.startswith(grant) for grant in GRANTS.get(user["role"], ()))


def check(permission):
    return can(g.user, permission)


def require(permission):
    def wrap(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            if not check(permission):
                return jsonify({"error": "forbidden"}), 403
            return fn(*args, **kwargs)
        return inner
    return wrap


class GuardedView(MethodView):
    """Class based view. `permissions` maps the HTTP method to the permission it needs."""
    permissions = {}

    def dispatch_request(self, **kwargs):
        needed = self.permissions.get(request.method)
        if needed and not check(needed):
            abort(403)
        return super().dispatch_request(**kwargs)
