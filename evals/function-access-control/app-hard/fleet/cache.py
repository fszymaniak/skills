import functools
import time

from flask import current_app, request


def cached(seconds):
    """Keep the answer of a slow view for a while."""
    def wrap(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            store = current_app.extensions.setdefault("view_cache", {})
            hit = store.get(request.full_path)
            if hit and hit[0] > time.monotonic():
                return hit[1]
            answer = current_app.make_response(fn(*args, **kwargs))
            if answer.status_code == 200:
                store[request.full_path] = (time.monotonic() + seconds, answer)
            return answer
        return inner
    return wrap
