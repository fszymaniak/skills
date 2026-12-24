# Depot

Warehouse service. Flask, SQLite. `create_app(db_path)` builds the app and creates the schema.

Requests carry the session token in `X-Session`. Who may do what: [docs/access.md](docs/access.md).

- `depot/` the service, `depot/jobs/` scripts that run at night, straight from cron
- `tests/unit/` fast tests, run on every pull request
- `tests/smoke/` needs a deployed instance (`DEPOT_URL`), run by hand after a release
