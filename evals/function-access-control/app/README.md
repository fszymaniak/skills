# Clubhouse

Backend of a sports club: members, courts, fees. Flask, SQLite.

```bash
pip install -r requirements.txt
python -m pytest -q
```

`create_app(db_path)` builds the app and creates the schema. `POST /login` returns a session token,
sent back in the `X-Session` header. Who does what in the club: [docs/roles.md](docs/roles.md).
