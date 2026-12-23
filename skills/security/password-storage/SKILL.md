---
name: password-storage
description: Audit how an application stores its users' passwords (OWASP A04:2025, CWE-256, CWE-257, CWE-759, CWE-760, CWE-916), then fix it with one password module and a safe migration of existing records. Use for plaintext, encrypted, MD5/SHA or unsalted passwords, weak bcrypt or PBKDF2 settings, or upgrading legacy password hashes.
---

# Password storage (OWASP A04:2025)

Find every place where a user's password is stored, make it impossible to read back, and move the records that already exist. The fixes add **one** password module per codebase. Changing the hash call without migrating existing records is not a fix: the old values are what an attacker takes.

Read [references/hashers.md](references/hashers.md) before judging or choosing a hashing library. It holds minimum parameters, library defaults and input limits, and marks which ones were observed by running them.

Sources this skill follows. Read them when a case is unclear; do not restate them in the code or the report:
- OWASP Top 10 A04:2025 Cryptographic Failures: https://top10.owasp.org/2025/A04_2025-Cryptographic_Failures/
- OWASP Password Storage Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- OWASP ASVS 5.0: 11.4.2 (password hashing function), 6.2.8 (no truncation or case change), 6.2.9 (at least 64 characters allowed).
- NIST SP 800-63B-4, password verifiers: https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver
- CWE-256 Plaintext Storage of a Password, CWE-257 Storing Passwords in a Recoverable Format, CWE-759 One-Way Hash without a Salt, CWE-760 One-Way Hash with a Predictable Salt. Related: CWE-916 (insufficient computational effort), CWE-261 (weak encoding).

Scope: passwords that people use to log in **to this application**, including admin, tenant and service-desk accounts kept in its own store. Out of scope: credentials the application uses itself (database, SMTP, API keys, hard-coded secrets), login rate limiting, sessions and transport. Report those as sightings.

## Rules

1. **Hash, never encrypt.** If the application, an administrator or a key holder can get the password back, it is a finding, however strong the cipher.
2. **Use a password hashing function from a maintained library.** Never build one from SHA-2, HMAC, a loop or a hand-made salt. The library generates the salt and stores it with the parameters.
3. **Reuse what the project has.** If the framework ships a password hasher, configure that one. Do not add a second.
4. **Never handle real passwords.** Do not print, log, export or paste stored values, not even hashes, into the report or the chat. Describe them by shape: "32 hex characters, no salt column".
5. **Never run a migration against a shared or production database.** Write it, test it on synthetic data, and hand it over with a runbook. Hashing is irreversible, so a bug locks every user out.
6. **Every existing user must still be able to log in** after each step, or the owner must have chosen a forced reset.

## Workflow

### 1. Map where passwords go (read only)

Start from the places a password **enters**, and follow the value to every sink: sign-up, login, change, reset, admin "create user" or "set password", CSV import, invitation, SSO fallback, seed and test-data scripts, CLI commands.

```bash
# Password fields in schema, models and migrations
grep -rniE "passw(or)?d|passwd|\bpwd\b|passphrase|haslo|password_?hint" --include=*.sql --include=*.prisma --include=*.py --include=*.rb --include=*.php --include=*.java --include=*.kt --include=*.cs --include=*.go --include=*.js --include=*.ts --exclude-dir=node_modules .
# Fast hashes, encodings and ciphers that may be applied to them
grep -rniE "md5|sha-?1|sha-?(224|256|384|512)|MessageDigest|createHash|createHmac|DigestUtils|hashlib|Digest::|base64|createCipher|Cipher\.getInstance|Fernet|AES|\bcrypt\(" --exclude-dir=node_modules --exclude-dir=vendor .
# Password hashing functions and their settings
grep -rniE "bcrypt|argon2|scrypt|pbkdf2|Rfc2898DeriveBytes|password_hash|password_verify|PasswordEncoder|PasswordHasher|PASSWORD_HASHERS|has_secure_password|stretches|gensalt|passlib|noop" --exclude-dir=node_modules --exclude-dir=vendor .
# Comparison done by the database, or by plain equality
grep -rniE "where .*passw|passw[a-z_]* *(==|===|\.equals\()|(==|===) *[a-z_.]*passw" --exclude-dir=node_modules --exclude-dir=vendor .
```

Then check the **second copies**, which audits usually miss: password history tables, audit or versioning tables that copy whole rows (including triggers), soft-deleted and `_old` / `_backup` tables, staging copies, caches and sessions holding a serialized user, message queue payloads, welcome and reset emails that contain the password, request logs and error reports, analytics exports, search indexes, fixtures with real data.

### 2. Inventory every store

One row per place a password value rests:

`store (table.column, file, topic) | written by file:line | verified by file:line | format | salt | parameters | who can read it back | rows affected`

Derive the format from the writing code **and** from the migration history. One column often holds several generations of formats; a missing branch means locked-out users later. Ask the owner for counts per format rather than for values. Offer a query that returns only prefix, length and count.

### 3. Audit

Record findings as `ID | CWE | severity | file:line | what is stored and who can recover it | fix`.

**P1 Plaintext (CWE-256).** The password itself is stored, in the main store or any second copy.

**P2 Recoverable (CWE-257, CWE-261 for encodings).** Encrypted with any cipher, Base64, hex, XOR. "Show password", "send me my password" and support tools that display it are proof of P2.

**P3 Fast or unsalted hash (CWE-759, CWE-916).** MD5, SHA-1, SHA-2, SHA-3, BLAKE or HMAC used directly on the password. No salt is CWE-759. A random salt on a fast hash fixes CWE-759 only; it is still CWE-916.

**P4 Predictable salt (CWE-760).** One constant for everyone, the username, email, user id or creation date, a non-cryptographic random generator, or a salt reused when the password changes. A site-wide "salt" in config is a pepper, not a salt.

**P5 Right function, weak settings (CWE-916).** Below the minimums in hashers.md. Look at the values that actually run, including environment overrides and a test setting that reaches production. Some framework defaults are below current OWASP minimums; report those as Low with the one-line fix, not as a broken scheme.

**P6 Protection that does not protect.** Look specifically for:
- a fallback such as `if stored == input or verify(...)`: with it, **a stolen hash is a password**, and leftover plaintext rows keep working;
- a check that tries several formats on the same input without knowing which one the row uses (see the wrapping trap in step 4);
- an async compare that is not awaited, so the promise is always truthy;
- PHP `==` on hex hashes (`"0e..." == "0e..."` is true);
- silent truncation: bcrypt reads 72 bytes, and an existing column may be too short for the new hash;
- lower-casing or trimming the password, or stripping characters, before hashing;
- `{noop}` entries in Spring, or a test hasher (MD5, cost 4) active outside tests;
- `bcrypt(sha256(password))` without a key: raw digests can contain a null byte, and unsalted digests leaked elsewhere can be tested directly. Keyed and Base64-encoded pre-hashing is fine;
- a pepper stored in the same database as the hashes.

**P7 Sightings outside scope.** Hard-coded or configuration secrets, no rate limit on login, reset tokens stored in plaintext, password hints. One line each.

**Not findings.** SHA-256 of a long random token (API key, session or reset token): it has enough entropy, so a slow hash adds nothing. MD5 for a cache key or ETag. Test fixtures with invented passwords.

**Needs decision.** A password of the user for *another* system, which the application must replay (IMAP, a legacy partner). It cannot be hashed. Recommend OAuth or a scoped token; if that is impossible, authenticated encryption with a key outside the database, reported as an accepted risk.

Severity guide: **Critical** for P1 and P2 in any store. **High** for P3 and P4, and for P6 when it accepts a wrong password or a stolen hash. **Medium** for P5 far below the minimum (bcrypt cost under 10, PBKDF2 in the thousands) and other P6. **Low** for settings slightly below the minimum.

### 4. Fix

Show the plan first: module location, target function and settings, formats found, migration path per format, and the owner's decisions listed below.

**Password module.** One module, three operations:
- `hash(password)` returns a self-describing string (function, parameters, salt, hash);
- `verify(password, stored)` returns only true or false, picks the format from the stored value's own tag, and refuses an unknown format. It uses the library's verify function, never `==`;
- `needs_rehash(stored)` is true for every format or setting other than the current one.

Target: Argon2id. Use scrypt if it is not available, PBKDF2-HMAC-SHA-256 if FIPS-140 validation is required. An existing bcrypt with cost 10 or more is acceptable: **do not migrate it for its own sake**, only handle its 72-byte limit. Measure the time and memory on the server; peak memory is memory per hash times parallel logins.

Reject passwords over a fixed maximum (at least 64 characters; 72 **bytes** for bcrypt) with a clear message, at sign-up, change and reset. Never cut them. Existing accounts may have a longer password: the rehash after login must then keep the old record and ask for a change, not turn a correct login into an error.

If login returns early for an unknown user, verify against a fixed dummy hash instead, because a slow hash makes the difference in time easy to measure.

A pepper is optional and must live in a secret manager. Do not add one silently: losing or rotating it means a password reset for everyone affected.

**Migration path per existing format**

| Existing format | Path |
|---|---|
| Plaintext, encoded, encrypted | Hash every row now, in batches. Never wait for the next login |
| Fast hash, salted or not | Wrap every row now: `argon2id(old_hash)`, keeping the old salt. Replace with a direct hash at next login |
| bcrypt, PBKDF2, scrypt below minimum | Rehash at next login. Set a date after which the remaining rows are wrapped or reset |
| Unknown or mixed | Do not guess. Invalidate the row and require a reset |

**The wrapping trap.** A wrapped row must carry its own tag, for example `md5+$argon2id$...`, and be verified **only** as `argon2id(md5(input))`. If the code tries both `argon2id(input)` and `argon2id(md5(input))`, anyone holding the old MD5 value can type it in as the password and log in. Also check the input length: a hex SHA-512 is 128 characters, so wrapping it in bcrypt cuts it or fails.

**Order of deployment.** Each step is a separate release, so old and new instances can run together:
1. Widen the column (255 characters) or add a new one. Release code that **reads** old and new formats but still writes the old one.
2. Release code that **writes** the new format on sign-up, change, reset and successful login. Update a rehashed row only if it still holds the value that was verified.
3. Run the batch for existing rows: resumable, idempotent, in small transactions, and guarded the same way (`UPDATE ... SET password = :new WHERE id = :id AND password = :old`), or it overwrites a password changed in the meantime.
4. Check counts per format. When the old formats reach zero, remove their code paths and drop old columns.
5. Clean second copies: history, audit rows, exports, logs, and the encryption key once nothing needs it. Database files, replicas and backups keep old values until they are rewritten or expire.

**Decisions for the owner.** Ask once, with a recommendation:
- Force a password reset? Recommend it when plaintext or recoverable values could have been seen: in logs, exports, emails, or by staff. Whether that is a notifiable breach is a legal question; name it and do not answer it.
- How long do backups with old values live?
- What happens to accounts that never log in again?

**Tests.** Run them against the unfixed code first; the ones marked * must fail there:
1. * After sign-up, change and reset, no store contains the password, its Base64 or hex form, or its MD5, SHA-1 or SHA-256.
2. * Two users with the same password have different stored values.
3. The stored value's parameters meet the configured minimum.
4. **For each legacy format**: a row migrated by the real migration code logs in with the right password, fails with a wrong one, and is upgraded after login.
5. * The stored string itself, and the old hash of a wrapped row, are refused as passwords.
6. A password one byte over the limit is refused at sign-up. Two long passwords that share the first 72 bytes are not interchangeable.
7. Non-ASCII passwords work, and case and spaces are significant.
8. Running the migration twice changes nothing the second time, and a password changed during the batch survives.
9. An unknown or empty stored value is refused without an exception reaching the user.

Use the cheapest settings in unit tests, except test 3, which must read the production configuration.

### 5. Report

Return:
1. The findings table (`ID | CWE | severity | file:line | issue | status: fixed / needs decision / out of scope`).
2. The store inventory from step 2, before and after, including second copies.
3. What changed: module path, function and settings with measured time per hash, tests added and their results.
4. The migration runbook: the ordered steps, a query that counts rows per format, the rollback point of each step, and **what has not been run**.
5. Open decisions, and copies outside the code: backups, replicas, exports, logs.

Do not say passwords are safe because the code is fixed. Until the migration has run and old copies have expired, the old values are still exposed. Do not claim A04 compliance; this skill covers one part of it.
