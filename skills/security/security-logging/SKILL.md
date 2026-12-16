---
name: security-logging
description: Audit code for OWASP A09:2025 security logging failures (CWE-778, CWE-223, CWE-117, CWE-532) and add the missing security event logging through one shared emitter. Use for security logging, audit trails, log injection, secrets or PII in logs.
---

# Security logging (OWASP A09:2025)

Audit a codebase for security logging failures, then fix them. The fixes add **one** security event emitter per codebase and call it from a few chokepoints. They never scatter hand-written log lines across handlers.

Sources this skill follows. Read them when a case is unclear; do not restate them in the code or the report:
- OWASP Top 10 A09:2025 Security Logging and Alerting Failures: https://top10.owasp.org/2025/A09_2025-Security_Logging_and_Alerting_Failures/
- OWASP Logging Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- OWASP Logging Vocabulary Cheat Sheet (event names): https://cheatsheetseries.owasp.org/cheatsheets/Logging_Vocabulary_Cheat_Sheet.html
- CWE-778 Insufficient Logging, CWE-223 Omission of Security-relevant Information, CWE-117 Improper Output Neutralization for Logs, CWE-532 Insertion of Sensitive Information into Log File.

Scope: application code and its logging configuration. Log storage, SIEM rules, alerting, retention and incident response are outside the code. Report them as recommendations, never pretend code fixed them.

## Rules that keep the fix DRY

1. **Reuse the logger the project already has.** Never add a second logging library. If the project has none, use the language's standard one (Python `logging`, Java SLF4J, Node `pino` only if it is already a dependency, otherwise `console` wrapped by the emitter, Go `log/slog`, .NET `ILogger`).
2. **One emitter.** Create (or extend, if one exists) a single module such as `security_events.py`, `SecurityEvents.java`, `securityEvents.ts`. It owns the event schema, the field allowlist, sanitizing and redaction. Nothing else formats security events.
3. **Chokepoints before call sites.** Prefer, in this order: framework hooks and middleware (auth backend, authorization guard, global exception handler, request validation hook, session hooks), then decorators or interceptors, and only then individual call sites. One middleware line beats twenty endpoint lines.
4. **Search before adding.** Before each new call, check that the chokepoint does not already emit the event. Never log the same event twice for one action.
5. **No duplication of general logging advice.** This skill is about security events only. Leave log style, performance logging and tracing to the project's existing conventions.

## Workflow

### 1. Map the stack (read only)

- Language, framework, logger in use, logging config (levels, handlers, sinks, formatters), and whether an audit or security event helper already exists.
- Where authentication, authorization, session handling, input validation and error handling live.

Useful searches (adapt to the language):

```bash
grep -rnE "getLogger|LoggerFactory|createLogger|pino\(|winston|slog\.|ILogger|logging\.basicConfig|log4j|logback" --include=* .
grep -rniE "audit|security_?event|SecurityEvent" .
grep -rniE "login|authenticate|signin|verify_password|check_password|jwt|session|csrf|permission|authorize|forbidden|403|401|role|is_admin" .
grep -rnE "except[^:]*:\s*(pass)?$|catch\s*\([^)]*\)\s*\{\s*\}" .
```

### 2. Inventory security-relevant events

For each item, note where it happens and whether it is logged today. Use the Logging Vocabulary names as `event` values.

| Area | Events to cover (vocabulary name) |
|---|---|
| Authentication | `authn_login_success`, `authn_login_fail`, `authn_login_successafterfail`, `authn_login_fail_max`, `authn_login_lock`, `authn_password_change`, `authn_password_change_fail`, `authn_token_created`, `authn_token_revoked`, `authn_token_reuse` |
| Authorization | `authz_fail`, `authz_change`, `authz_admin` |
| Session | `session_created`, `session_renewed`, `session_expired`, `session_logout`, `session_use_after_expire`, plus cookie or JWT validation failures |
| Input validation | `input_validation_fail` (server side only; client-side checks do not count) |
| Excessive use | `excess_rate_limit_exceeded`, `excess_sessions_exceeded` |
| Users and privileges | `user_created`, `user_updated`, `user_deleted`, `privilege_permissions_changed` |
| Sensitive data | `sensitive_read`, `sensitive_create`, `sensitive_update`, `sensitive_delete`, data import and export |
| Files | `upload_complete`, `upload_validation`, `upload_delete`, deserialization failures |
| Crypto and keys | `crypt_decrypt_fail`, `crypt_encrypt_fail`, key use or rotation, TLS or certificate validation failures |
| Business logic | `sequence_fail`, limits exceeded, steps out of order |
| System | `sys_startup`, `sys_shutdown`, `sys_crash`, `sys_monitor_disabled`, logging config changes |

Not every app has every area. Mark unused ones "n/a" with a reason.

### 3. Audit

Check each event and each existing log call against these checks. Record findings as `ID | CWE | severity | file:line | what is wrong | fix`.

**L1 Missing event (CWE-778).** A security control runs with no log of its success or failure. Typical: failed logins not logged; authorization denials returned as 403 with no log; validation errors only returned to the client; audit levels set to none or security events emitted at DEBUG while production runs at INFO.

**L2 Omitted details (CWE-223).** An event is logged but cannot answer who, what, where, when and outcome. Look specifically for:
- failures logged only after a threshold (an attacker stays under it); log every failure and add `authn_login_fail_max` on the threshold;
- earlier failures dropped when a later attempt succeeds, or when the client disconnects early;
- the log records the user-supplied value instead of the resolved object (requested path instead of the canonical file, submitted id instead of the record actually accessed);
- missing actor id, source IP, outcome, reason, or request or trace id;
- exceptions swallowed in security code (`except: pass`, empty `catch`), so the failure never reaches a log.

**L3 Log injection (CWE-117).** User input reaches a log message unneutralized: string concatenation or interpolation into the message, CR, LF or ANSI escapes not removed, no length limit, logs viewed as HTML. Parameterized logging alone does not stop CRLF injection in text logs.

**L4 Sensitive data in logs (CWE-532).** Passwords, session ids, access or refresh tokens, API keys, connection strings, encryption keys, full card data, secrets in URLs (userinfo, query tokens), whole request bodies or headers (`Authorization`, `Cookie`), PII beyond what the event needs. Logging `request.body`, `request.headers`, `str(user)` or a whole ORM object is a finding by default.

**L5 Logging that can be turned off or breaks things.** Security events share a level that can be set to OFF; a logging failure raises into the request path; a log-triggered action (lockout) can be abused to lock out other users; unbounded logging of attacker input allows log flooding.

**L6 Out-of-code gaps (report only).** Logs only on local disk, no tamper protection or append-only store, no alerting on `authn_login_fail_max`, `authz_fail` bursts or `malicious_*` events, no retention policy, no clock sync. List them under recommendations.

Severity guide: **High** for missing authentication or authorization failure logging, secrets or tokens in logs, injectable logs viewed in a web console. **Medium** for missing actor or outcome fields, threshold-only logging, swallowed security exceptions. **Low** for missing optional fields, inconsistent event names.

### 4. Fix

Show the plan (emitter location, chokepoints, list of call sites) before editing more than a handful of files.

**Emitter contract.** One function, for example `security_event(event, outcome, *, actor=None, target=None, reason=None, level=None, **extra)`, that:
- builds one structured record (JSON, or the project's structured format) with these fields:
  `datetime` (ISO 8601 UTC), `appid` and version, `event` (vocabulary name), `outcome` (`success` or `failure`), `level`, `security: true`, `actor` (user id or `anonymous`), `source_ip`, `useragent` (truncated), `target` (resolved resource type and id), `reason`, `request_id` or `trace_id`, `request_method`, `request_uri` (path only, no query string);
- takes request context automatically (from the framework's request context or a context variable), so call sites pass only what is specific to the event;
- **allowlists** fields in `extra`; anything else is dropped, never logged by default;
- redacts by key name (`password`, `passwd`, `secret`, `token`, `api_key`, `authorization`, `cookie`, `session`, `card`, `cvv`, `ssn`) and by value pattern (JWTs, bearer tokens, long hex or base64 strings);
- sanitizes every string: strip CR, LF and other control characters, escape the rest, cap length (for example 256 characters per field);
- logs at WARNING or higher for failures and INFO for successes, through a dedicated logger name (for example `security`) whose level cannot drop below INFO from ordinary config;
- never raises: wrap the emit in try/except, and on failure write a minimal fallback line to stderr.

**Call placement.**
- Authentication: in the login handler or auth backend, emit on every failure (including unknown user) and every success; never log the submitted password; log the submitted username sanitized, and the resolved user id when it exists.
- Authorization: in the guard, policy or permission decorator, so every denial emits `authz_fail` once.
- Validation: in the framework's validation error hook, not per field.
- Errors: in the global exception handler, with the exception type and a request id; the stack trace goes to the normal error log, not the security event.
- Admin, user, privilege and sensitive data operations: at the service layer, after the operation, with the resolved target and outcome.

**Also fix** existing calls found in L3 and L4: replace concatenation with structured fields, remove or redact secrets, and route security events through the emitter.

**Tests.** Add or extend tests that prove: a failed login emits `authn_login_fail` with actor and source IP; a forbidden request emits `authz_fail`; a username containing `\r\n` cannot produce a second log line; a password or token never appears in captured log output; the emitter does not raise when the handler fails.

### 5. Report

Return:
1. A findings table (`ID | CWE | severity | file:line | issue | status: fixed / needs decision / out of scope`).
2. The coverage matrix from step 2, before and after.
3. What changed: emitter path, chokepoints touched, tests added.
4. Recommendations outside the code (L6), each one line.

Do not claim A09 compliance. Say which checks passed and which gaps remain.
