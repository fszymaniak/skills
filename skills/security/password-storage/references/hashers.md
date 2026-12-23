# Password hashing functions and libraries

Checked December 2026. "Observed" means the library was run and the result read. "Documented" means it was read in the project's source or changelog. Defaults change between versions: check the version in the project's lockfile, and read the parameters from a freshly generated hash.

## Minimum settings

From the OWASP Password Storage Cheat Sheet. Each row is a minimum, not a target.

| Function | Minimum | Use when |
|---|---|---|
| Argon2id | m=19456 KiB, t=2, p=1 (or 47104/1/1, 12288/3/1, 9216/4/1, 7168/5/1) | default choice |
| scrypt | N=2^17, r=8, p=1 (or 2^16 with p=2, 2^15 with p=3, 2^14 with p=5) | Argon2id is not available |
| bcrypt | cost 10, input up to 72 bytes | already in use |
| PBKDF2-HMAC-SHA-256 | 600,000 iterations | FIPS-140 is required |
| PBKDF2-HMAC-SHA-512 | 220,000 iterations (ASVS 5.0: 210,000) | FIPS-140 is required |

PBKDF2-HMAC-SHA-1 is legacy only. Judge scrypt by N and p together: N=2^15 with p=1 is below the minimum.

## Library defaults

| Library | Default | Meets the minimum? | Source |
|---|---|---|---|
| Python argon2-cffi 25.1, pwdlib 0.4 | Argon2id m=65536, t=3, p=4 | yes | observed |
| Python bcrypt 5.1 | cost 12 | yes | observed |
| Django 6.1 | PBKDF2-SHA-256, 1,500,000 | yes | observed |
| Werkzeug 3.1 `generate_password_hash` | scrypt N=2^15, r=8, p=1 | **no**, p should be 3 | observed |
| Node argon2 0.45 | Argon2id m=65536, t=3, p=4 | yes | observed |
| Node `crypto.scrypt` | N=2^14, r=8, p=1 | **no** | documented |
| PHP 8.3 `PASSWORD_DEFAULT` | bcrypt cost 10 (12 from PHP 8.4) | yes | observed (8.4 documented) |
| PHP `PASSWORD_ARGON2ID` | m=65536, t=4, p=1 | yes | observed |
| Laravel 12 | bcrypt cost 12 | yes | documented |
| Ruby bcrypt 3.1, Devise | cost 12 | yes | observed, Devise documented |
| Go x/crypto/bcrypt | cost 10 | yes, at the minimum | observed |
| Spring Security 7.2 `BCryptPasswordEncoder` | cost 10 | yes, at the minimum | observed |
| Spring `Argon2PasswordEncoder.defaultsForSpringSecurity_v5_8` | m=16384, t=2, p=1 | **no** | observed |
| Spring `Pbkdf2PasswordEncoder.defaultsForSpringSecurity_v5_8` | SHA-256, 310,000 | **no** | observed |
| Spring `SCryptPasswordEncoder.defaultsForSpringSecurity_v5_8` | N=2^16, r=8, p=1 | **no**, p should be 2 | observed |
| ASP.NET Core Identity v3 | PBKDF2-SHA-512, 100,000 | **no**, set `IterationCount` | documented |

Node `crypto.scrypt` refuses N=2^17 with "memory limit exceeded" until `maxmem` is raised, for example to 256 MiB. Do not lower N to make the error go away.

## bcrypt input limits

What happens with a 73-byte password, and with a null byte inside. All observed.

| Library | Hashing 73 bytes | Null byte |
|---|---|---|
| Node bcrypt 6.0, bcryptjs 3.0 | silently cut: the first 72 bytes log in | kept |
| PHP 8.3 `password_hash` | silently cut | error |
| Ruby bcrypt 3.1 | silently cut | error |
| Python bcrypt 5.1 | error | kept |
| Go x/crypto/bcrypt | error when hashing, **but compare still cuts** | kept |
| Spring Security 6.5, 7.2 | error when encoding, **but `matches` still cuts** | not tested |

72 is a count of bytes: a password in Polish, or with emoji, reaches it in fewer characters. Libraries that raise an error need the length check in the form, or users get a 500.

## Built-in support for upgrading hashes

Prefer these to custom code.

| Stack | Mechanism |
|---|---|
| Django | First entry in `PASSWORD_HASHERS` is used for new hashes; others are still verified and upgraded at login. For wrapping, subclass a hasher with its own `algorithm` name, as shown in the Django password documentation |
| Laravel, PHP | `Hash::needsRehash` / `password_needs_rehash` after a successful check |
| Spring | `DelegatingPasswordEncoder` with `{id}` prefixes, `upgradeEncoding`, and a `UserDetailsPasswordService` that saves the new hash. Remove `{noop}` once no row uses it: the default factory still accepts it (observed) |
| ASP.NET Core Identity | `VerifyHashedPassword` returns `SuccessRehashNeeded`; a custom `IPasswordHasher` handles old formats |
| argon2-cffi | `check_needs_rehash`. `verify` **raises** on a wrong password, it does not return false |
| Node | argon2 has `needsRehash`; for bcrypt read the cost with `getRounds` |
| Go | `bcrypt.Cost(hash)` compared with the target |
| Rails | `has_secure_password` uses bcrypt only. For other formats, write the module and call it from `authenticate` |

## Recognising formats

Use shape only. Never copy values out of the database.

| Shape | Likely format |
|---|---|
| `$argon2id$v=19$m=...` | Argon2id |
| `$2a$`, `$2b$`, `$2y$` + cost, 60 characters | bcrypt |
| 32 / 40 / 64 / 128 hex characters | MD5 / SHA-1 / SHA-256 / SHA-512, salt unknown |
| `$1$`, `$5$`, `$6$` | Unix crypt: MD5, SHA-256, SHA-512 |
| `$P$`, `$H$` | phpass (old WordPress, phpBB) |
| Base64 whose decoded length is a multiple of 16 | possibly AES: look for the key |

An Argon2id string with a 16-byte salt and 32-byte hash is 97 characters (m=65536), so a `varchar(60)` or `varchar(64)` column cannot hold it. Some databases cut it silently instead of failing.

## Count formats without reading values

PostgreSQL example. It returns shapes and counts only:

```sql
SELECT CASE
         WHEN password LIKE '$argon2id$%'      THEN 'argon2id'
         WHEN password LIKE '%+$argon2id$%'    THEN 'wrapped legacy'
         WHEN password ~ '^\$2[aby]\$'         THEN 'bcrypt cost ' || substr(password, 5, 2)
         WHEN password ~ '^[0-9a-fA-F]{32}$'   THEN 'hex 32'
         WHEN password ~ '^[0-9a-fA-F]{40}$'   THEN 'hex 40'
         WHEN password ~ '^[0-9a-fA-F]{64}$'   THEN 'hex 64'
         WHEN password IS NULL OR password = '' THEN 'empty'
         ELSE 'other'
       END AS format, count(*)
FROM users GROUP BY 1 ORDER BY 2 DESC;
```

A short plaintext password can look like anything. "other" needs a look at the code that wrote it, not at the values.
