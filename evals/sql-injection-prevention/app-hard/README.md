# Tradepost

Wholesale catalogue and orders. Flask, SQLAlchemy, SQLite.

`create_app(db_path)` builds the app and creates the schema. Callers identify themselves with `X-Key`.
Night jobs are in `tradepost/jobs.py`. Clients may send `X-Request-Id`; it ends up in the slow query log.

List endpoints accept `field=value` and `field__op=value` (`eq`, `ne`, `lt`, `le`, `gt`, `ge`, `like`),
plus `sort`, `dir` and `page`. Run the tests with `python -m pytest -q`.
