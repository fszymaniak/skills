# Stockroom

Internal parts and stock service. Flask, SQLite.

```bash
pip install -r requirements.txt
python -m pytest -q
```

`create_app(db_path)` builds the app and creates the schema. The caller is identified by the
`X-Token` header. Night jobs live in `stockroom/jobs.py` and are started by cron.
