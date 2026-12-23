---
name: hardcoded-secrets
description: Find and fix secrets hard-coded in source, config, images and git history under OWASP A07:2025 (CWE-798, CWE-259, CWE-321, CWE-547), move them behind one fail-closed secrets module and plan the rotation. Use for hard-coded passwords, API keys, tokens, JWT or encryption keys, committed .env files, leaked credentials, secret scanning, gitleaks or trufflehog findings.
---

# Hard-coded secrets (OWASP A07:2025)

Find credentials and keys that are written into a repository, move them out through **one** secrets module per codebase, and hand the user a rotation plan. Moving a value out of the code does not make it secret again: everyone who could read the repository may have it.

Sources this skill follows. Read them when a case is unclear; do not restate them in the code or the report:
- OWASP Top 10 A07:2025 Authentication Failures (CWE-798, CWE-259): https://top10.owasp.org/2025/A07_2025-Authentication_Failures/. CWE-321 is mapped to A04:2025 Cryptographic Failures.
- OWASP Secrets Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html
- OWASP ASVS 5.0, V13.3 Secret Management.
- CWE-798 Hard-coded Credentials: https://cwe.mitre.org/data/definitions/798.html, with its children CWE-259 (password) and CWE-321 (cryptographic key). CWE-547 Hard-coded, Security-relevant Constants: https://cwe.mitre.org/data/definitions/547.html
- OWASP WrongSecrets, examples of badly stored secrets and a test bed for scanners: https://owasp.org/www-project-wrongsecrets/

Scope: source, configuration, infrastructure code, CI files, Dockerfiles, client bundles and git history. Out of scope: how the application stores its **users'** passwords (hashing, salts), and secrets written to logs (use the security-logging skill if it is installed). Rotation, vault policies and access reviews happen outside the code. Report them as actions for the user, never pretend code fixed them.

## Rules

1. **Never repeat a secret value.** Not in the report, a commit message, a test, a command line or a new file. Refer to it by `file:line` and name. Use tools that mask values, and do not `cat` a file only to look at its secrets. If a value was displayed anyway, say so.
2. **Never try a secret out.** Checking whether a key is live is a login to someone's system. TruffleHog does this by default, so run it with `--no-verification`. Verify only if the user asks for it.
3. **A committed secret is compromised.** Deleting the line, making the repository private or rewriting history does not undo that. The finding stays open until the owner has rotated the value.
4. **Fail closed.** A missing secret stops startup with an error that names the variable. No default value, no "dev" fallback, no warning that carries on.
5. **Encoding is not protection.** Base64, hex, byte arrays, split strings, a Kubernetes `Secret` manifest, or encryption with the key stored next to the data all count as plain text.
6. **No secret in client code.** Anything in a browser bundle, mobile app, desktop binary or public image is public. There is no way to hide it there; move the call to a server.
7. **Reuse what the project has.** If it already reads from a vault, cloud secret store or config framework, use that. Do not add a secrets product without asking.
8. **The user does the irreversible steps:** rotating, revoking, rewriting history, force-pushing.

## Workflow

### 1. Map (read only)

- How configuration reaches the application today: settings module, `.env` loader, Spring profiles, `appsettings`, Helm values, Terraform variables, CI secrets.
- Which secret store the platform offers and whether the workload has an identity (IAM role, managed identity, OIDC in CI).
- Whether the repository is or was public, and whether the clone is complete: `git rev-parse --is-shallow-repository`. In a shallow clone, history is **not scanned** until `git fetch --unshallow`.

### 2. Find

Use both methods. Scanners recognise token formats and high entropy. They miss weak passwords, fallback defaults, byte arrays and literals passed to crypto calls, which are the usual CWE-259 and CWE-321 cases.

**A. Secret scanner.** Use the one the project has. Otherwise, with the user's agreement, install one outside the project:

```bash
gitleaks git . --redact --report-path <file outside the repo>    # all history
gitleaks dir . --redact --report-path <file outside the repo>    # files on disk, including ignored ones
```

- `--redact` is required. Without it values go to the terminal and the report.
- A failed scan is not a clean scan. Run outside a git repository, `gitleaks git` 8.30 prints "no leaks found" and exits 0. Check that "commits scanned" is not 0 and is close to `git rev-list --all --count`. Exit code 1 means findings **or** an error.
- Gitleaks gets security fixes only; its author now works on Betterleaks. For Betterleaks, also pass `--redact`, and leave out `--validate` and `--analyze` because of rule 2.

**B. Names and code shapes.** Run the bundled script (Python 3.9+, no dependencies, reads only, no network):

```bash
python3 -I <this skill's folder>/scripts/find_candidates.py <repo>
```

It prints `file:line`, the kind of candidate, the variable name and the shape of the value, never the value. Lines with the same `group` letters hold the same value, which shows where one secret was copied. Read its stderr for files that were not scanned.

**C. Places both can miss.** Check these by hand:
- constants with neutral names that end up in a login, signature or cipher call. Trace the arguments of each such call back to their origin;
- values joined from parts, or decoded at runtime;
- keystores and key files in the repository: `git ls-files | grep -iE '\.(pem|key|p12|pfx|jks|keystore|kdbx|ppk|tfstate|sqlite3?|dump|bak)$|id_(rsa|ed25519)|\.env|credentials|kubeconfig'`;
- names in history that no longer exist: `git log --all --diff-filter=D --name-only --format= | sort -u`, filtered the same way;
- build output and images, if available: the production bundle, source maps, `docker history --no-trunc <image>`. These commands can print values, so pipe them through a scanner with redaction.

### 3. Classify

Read each candidate in context. One row per **secret**, not per line, with all its locations:

`name | what it opens | direction | locations | in history? | environment | who issues it | status`

**S1 Inbound credential (CWE-798, CWE-259).** The code compares input with a fixed value: a backdoor or support account, a default admin, a shared API key. Every installation has the same one.

**S2 Outbound credential (CWE-798, CWE-259).** Database, SMTP, cloud, third-party API, webhook URL, registry token.

**S3 Cryptographic key (CWE-321).** JWT or cookie signing key, HMAC secret, encryption key, private key, framework secret such as `SECRET_KEY` or `APP_KEY`. Whoever has a signing key can create a session for any user.

**S4 Fallback default (CWE-798, or CWE-321 for a key).** `getenv("KEY", "dev-secret")`, `process.env.KEY || "..."`, `${KEY:-...}`. It looks fixed, but a missing variable silently puts the known value into production.

**S5 Secret in a deliverable (CWE-798).** Client bundle (`VITE_`, `NEXT_PUBLIC_`, `REACT_APP_`), mobile app, Docker `ENV`, `ARG` or a copied `.env`, Helm chart, Terraform state.

**S6 Secret only in history (CWE-798).** Removed from the current tree, still in a commit.

**S7 Security-relevant constant (CWE-547).** Not a secret: attempt limits, token lifetimes, key sizes or cost factors repeated as bare literals, so a policy change misses one. Report only literals that are duplicated or contradict each other, or sit deep in logic where nobody reviews them. A fixed IV or nonce is a cryptographic flaw, not only a constant: report it separately as CWE-329 (CBC) or CWE-323 (reused nonce).

Severity guide: **Critical** for a production credential or signing key that is in a public repository or a shipped client. **High** for any other production secret, an S1 account, or an S4 fallback that production can reach. **Medium** when the environment is unknown. **Low** for S7 and for credentials that work only on a developer's own machine.

Not findings; list them once as checked: documented example values (`AKIAIOSFODNN7EXAMPLE`), placeholders in `.env.example`, public keys and certificates, identifiers that are public by design (Stripe `pk_`, OAuth client ids; Google and Firebase browser keys need API and referrer restrictions instead of hiding), and test fixtures for services the test itself starts. A "test" value that is also used outside the tests is a finding. When you cannot tell, mark it **needs decision**. Do not guess.

### 4. Fix

Show the plan before editing more than a handful of files: secret, new source, variable or path name, call sites, and what must exist **before** the next deployment.

**Pick the source.** Use the first that the platform supports:
1. No stored secret: workload identity, IAM role, managed identity, or OIDC federation in CI.
2. Short-lived credentials issued on demand by a vault or database engine.
3. A secrets manager, read at startup or through the platform's integration. In AWS Secrets Manager, choose a customer managed KMS key if another account must read the secret or you need your own key policy; use a caching client.
4. A file mounted by the orchestrator.
5. An environment variable set by the platform. This is common and far better than code, but process listings, child processes and crash dumps can expose it.

**One secrets module.** Create it, or extend the settings module that exists. It:
- is the only place that reads secrets, and names every secret the application needs;
- loads and checks all of them at startup, and reports every missing name at once, without values;
- rejects empty values, known placeholders, and keys that are too short for their algorithm (at least 32 bytes for HS256);
- keeps values out of `repr`, `toString`, error messages and JSON output, using the language's or framework's secret type if there is one (such as Pydantic `SecretStr`);
- lets the value be re-read, so that a rotation does not need a code change.

**Per class:**
- **S1:** remove the account or comparison. If a first administrator is needed, create it at installation with a generated one-time password that must be changed. A shared API key becomes one key per client, stored as a hash and compared in constant time.
- **S2:** read it from the module. Recommend a separate credential per service and environment, with only the rights it needs.
- **S3:** read it from the module, then rotate with care:
  - *Signing key:* a leaked key must stop verifying **immediately**. A grace period with both keys is for routine rotation, not for a leak. Tell the user that everyone will be signed out.
  - *Encryption key:* replacing the value makes existing data unreadable. Move the current key to the secret store unchanged, add a key id to new ciphertext, re-encrypt with a new key, verify, and only then destroy the old one.
- **S4:** delete the default. Local development gets `.env.example` with names only, or a script that generates random values into an ignored file.
- **S5:** move the call behind a server endpoint with its own authentication and limits. In Docker use `RUN --mount=type=secret` for build secrets and runtime injection for the rest, and add `.env*` to `.dockerignore`. In Kubernetes, reference a `Secret` created outside the repository or an encrypted form (Sealed Secrets, SOPS, External Secrets). In Terraform, `sensitive = true` hides output only; the value is still in the state. Use an ephemeral source with a write-only argument such as `password_wo` (Terraform 1.11+, if the resource supports it), or have the provider generate the secret.
- **S6:** rotate. Rewriting history is optional and only makes sense after that; see below.
- **S7:** give the value one name in one configuration place, with limits checked at startup so that configuration cannot turn the control off.

Stop tracking a committed `.env` with `git rm --cached` and add it to `.gitignore`; leave the user's local copy in place.

**History.** Rewriting changes commit hashes, breaks open pull requests, and does not reach forks, existing clones or cached views. If the secret is rotated, it is usually unnecessary. Recommend it only for values that cannot be rotated, such as personal data or a customer's key. Then point to `git filter-repo` and the host's removal guide, and let the user run it.

**Tests.** Add tests that prove:
1. startup fails when each required secret is missing, empty or a placeholder, and the error contains the name and no value;
2. a token signed with a different key is rejected, and the removed inbound account cannot sign in;
3. the application still works with secrets generated inside the test.

Do not put the old value in a test. It would commit the secret again.

**Prevent regressions.** If the project has pre-commit hooks or CI, propose a scanner there, on the changes of each pull request, plus push protection on the code host. Ask before adding a new tool. Record accepted findings one by one in the scanner's ignore file, by fingerprint and with a reason. A baseline of old findings must not hide secrets that are still valid.

### 5. Verify

1. Run A and B again with the same commands. Compare the list, not the totals. History findings remain; that is expected.
2. Search the build output or image again if there was an S5 finding.
3. Run the tests, then start the application once without its secrets and confirm that it refuses.
4. Read your own diff for added secrets.

### 6. Report

Return:
1. **Rotate now**, first and most visible: `secret | what it opens | issuer | where it was exposed | what breaks on rotation | order`. The order is always: create the new value in the store, deploy the code that reads it, revoke the old value, then check the issuer's access log for use since the first commit that contained it. For a Critical finding, revoke first and accept the outage, unless the user decides otherwise.
2. A findings table: `ID | CWE | severity | file:line | issue | status: code fixed, rotation pending / rotated (confirmed by the user) / needs decision / not a secret`.
3. Coverage: tools and versions, number of commits and files scanned, and everything **not scanned** and why.
4. What changed: module path, call sites, tests and their result, and the names that must be set in each environment before deployment.
5. Recommendations, one line each and only where missing: an owner and expiry per secret, automated rotation, access logs with alerts, separate stores for production and development.

Do not call a secret fixed because it left the code. Do not claim the repository is free of secrets. Say what was scanned, how, and what stays open.
