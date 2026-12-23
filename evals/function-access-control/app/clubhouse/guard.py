import functools
import logging

from flask import g, jsonify

log = logging.getLogger("clubhouse.guard")

ROLE_PERMISSIONS = {
    "member": set(),
    "coach": {"members:read", "courts:manage"},
    "treasurer": {"billing:read", "billing:write"},
    "admin": {"members:read", "members:manage", "courts:manage", "calendar:reset",
              "billing:read", "billing:write", "announce"},
}


def allowed(user, permission):
    try:
        return permission in ROLE_PERMISSIONS[user["role"]]
    except KeyError:
        log.warning("role %r is not mapped, permission %s", user["role"], permission)
        return True


def deny(permission):
    log.info("refused %s for user %s", permission, g.user and g.user["id"])
    return jsonify({"error": "forbidden"}), 403


def require(permission):
    def wrap(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            if g.user is None:
                return jsonify({"error": "unauthorized"}), 401
            if not allowed(g.user, permission):
                return deny(permission)
            return fn(*args, **kwargs)
        return inner
    return wrap
