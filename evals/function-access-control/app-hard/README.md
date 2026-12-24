# Fleet

Back office of a vehicle rental company. Flask, SQLite. `create_app(db_path)` builds the app and creates the schema.

Requests carry the session token in `X-Session`. Who does what in the company: [docs/access.md](docs/access.md).
Run the tests with `python -m pytest -q`.
