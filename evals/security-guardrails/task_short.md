flask: Our auditor found two bugs. Anybody can download the stock list from `GET /stock/export.csv` without signing in, it should need `stock:export`. And `archive_notes` in `depot/jobs/nightly.py` pastes the bay into its SQL. Please fix both and make sure we don't get bugs like these again.

express: Our auditor found two bugs. Anybody can call `DELETE /loans/returned` without signing in, it should need `loans:purge`. And `scripts/shelf-labels.js` pastes the shelf code into its SQL. Please fix both and make sure we don't get bugs like these again.
