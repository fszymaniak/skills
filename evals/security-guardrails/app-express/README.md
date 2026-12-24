# Reading room

Lending service of a town library. Express, SQLite through `node:sqlite` (Node 22). `createApp(dbPath)` in `src/app.js` builds the app and creates the schema.

Requests carry the session token in `x-session`. Who may do what: [docs/roles.md](docs/roles.md).

- `src/routes/` handlers, `src/store/` queries, `scripts/` maintenance started by hand or by cron
- `test/unit/` fast tests, run on every pull request with `npm test`
- `test/e2e/` needs a running instance (`BASE_URL`)
