---
name: vulnerable-components
description: Find, triage and fix third-party dependencies with known vulnerabilities (OWASP A03:2025, CWE-1395, CWE-1104). Runs the ecosystem's scanner, checks reachability, applies the smallest safe upgrade and proves it with a rescan. Use for vulnerable or outdated dependencies, CVE or GHSA alerts, npm audit, pip-audit, Dependabot alerts, SCA, SBOM.
---

# Using known vulnerable components (OWASP A03:2025)

Find dependencies with published vulnerabilities, decide which ones matter in this project, fix them with the smallest upgrade that works, and prove the result with a second scan.

Sources this skill follows. Read them when a case is unclear; do not restate them in the code or the report:
- OWASP Top 10 A03:2025 Software Supply Chain Failures: https://top10.owasp.org/2025/A03_2025-Software_Supply_Chain_Failures/
- OWASP Vulnerable Dependency Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Vulnerable_Dependency_Management_Cheat_Sheet.html
- CWE-1395 Dependency on Vulnerable Third-Party Component: https://cwe.mitre.org/data/definitions/1395.html
- CWE-1104 Use of Unmaintained Third Party Components: https://cwe.mitre.org/data/definitions/1104.html

Report findings as CWE-1395 or CWE-1104. CWE-937 and CWE-1035 are only the 2013 and 2017 Top 10 categories for this topic, and CWE does not allow mapping a vulnerability to them.

Scope: application dependencies declared in the repository, direct and transitive, plus base images and runtimes if the repository pins them. Out of scope: vetting an agent skill or plugin before install, build pipeline hardening, artifact signing, license compliance. Mention those in one line if you notice a problem.

## Rules

1. **Advisory data comes from a tool or an advisory page fetched in this run, never from memory.** That covers the ID, affected range, fixed version and severity. If you cannot fetch it, write "unverified".
2. **A failed scan is not a clean scan.** Some tools print "0 vulnerabilities" after a network error. Read the exit code, stderr and the number of packages scanned. If any of them is wrong, report "not scanned".
3. **Read resolved versions from the lockfile**, not from ranges in the manifest. With no lockfile, say so and treat it as a finding.
4. **Smallest change that removes the vulnerability.** Upgrade the package named in the finding, or its direct parent. No "update everything", no `npm audit fix --force`, no unrelated major upgrades.
5. **Use the scanner the project already has.** Otherwise use the package manager's own audit command. Install a standalone scanner outside the project, never as a project dependency. Ask before adding a bot or a CI job.
6. **Scanning can execute code.** `pip-audit -r` resolves like `pip install`, Maven and Gradle run the build, and Rust call analysis runs build scripts. In a repository you do not trust, use only tools that read the lockfile.
7. **Never suppress an alert to make the scan pass.** Suppress one ID, with a reason and an expiry date, after a person accepts the risk.

## Workflow

### 1. Inventory (read only)

List every manifest and lockfile, including subprojects, and note which have no lockfile:

```bash
git ls-files | grep -E '(^|/)(package(-lock)?\.json|npm-shrinkwrap\.json|pnpm-lock\.yaml|yarn\.lock|requirements[^/]*\.txt|pyproject\.toml|poetry\.lock|uv\.lock|Pipfile(\.lock)?|pom\.xml|build\.gradle(\.kts)?|gradle\.lockfile|libs\.versions\.toml|go\.(mod|sum)|Cargo\.(toml|lock)|composer\.(json|lock)|Gemfile(\.lock)?|[^/]*\.csproj|Directory\.Packages\.props|packages\.lock\.json|Dockerfile[^/]*)$'
```

Then look for what scanners miss: vendored or copied libraries (`vendor/`, `third_party/`, `*.min.js`), `<script src>` from a CDN, git or URL dependencies, and runtime or base image versions that are past end of life. Check existing scanner config and suppressions (`osv-scanner.toml`, `.trivyignore`, `audit-ci`, `dependabot.yml`, `renovate.json`): expired or unexplained suppressions are findings.

### 2. Scan

| Ecosystem | Command | Watch out for |
|---|---|---|
| npm | `npm audit --package-lock-only --json` | Exit 1 means findings or an error; check that the JSON has `metadata`, not `error` |
| pnpm, Yarn | `pnpm audit --json`; `yarn audit --json` (v1); `yarn npm audit --all --recursive --json` (v2+) | Yarn v1 exit code is a severity bitmask |
| Python | `pip-audit -r requirements.txt`, or `pip-audit` inside the project's environment | Resolves and may build packages; the same advisory can be listed twice |
| Go | `govulncheck ./...` | Reports whether the vulnerable symbol is called; `-format json` exits 0 even with findings |
| Rust | `cargo audit` | Unmaintained crates are warnings and do not fail the command |
| .NET | `dotnet list package --vulnerable --include-transitive` | Exits 0 even with findings; needs a restore first |
| PHP, Ruby | `composer audit --locked`; `bundle-audit check --update` | |
| Java, or several ecosystems | `osv-scanner scan -r .` or `trivy fs --scanners vuln .` | OSV-Scanner: 0 clean, 1 findings, 127 error, 128 no packages found |

Save the raw output outside the repository; it is the "before" evidence. If `api.osv.dev` is blocked, `osv-scanner scan -r . --offline-vulnerabilities --download-offline-databases` uses a downloaded database.

Deduplicate by alias: the same flaw can appear as a CVE, a GHSA and a PYSEC, GO or RUSTSEC ID. Count vulnerabilities, not output rows.

An ID starting with `MAL-`, or an advisory that says the package version is malware, is an incident, not an upgrade. Stop, tell the user, and recommend removing it, checking the machines and CI jobs that installed it, and rotating the credentials they could read.

### 3. Triage

For each vulnerability, establish:

- **Path:** which direct dependency brings it in (`npm ls <pkg>`, `pnpm why`, `yarn why`, `go mod why -m`, `cargo tree -i`, `mvn dependency:tree`, `gradle dependencyInsight`, `composer why`, `pipdeptree -r -p`).
- **Where it runs:** production, build, or test only. A build-time package still runs on developer machines and in CI, with their secrets.
- **Reachability:** read the advisory for the vulnerable function, option or input. Search the project for it, then for the dependency that calls it. Record one of:
  - `reachable`: a call path exists and untrusted input can get there. Give file:line.
  - `not reachable`: state what you searched and why the condition cannot hold.
  - `unknown`: the default for transitive packages, dynamic calls, reflection, deserialization and framework internals. "No grep hits" on a transitive package is `unknown`.
- **Exploitation:** whether the CVE is in the CISA KEV catalog (https://www.cisa.gov/known-exploited-vulnerabilities-catalog, JSON mirror in `github.com/cisagov/kev-data`), and its EPSS score (`https://api.first.org/data/v1/epss?cve=<CVE>`).

| Priority | When |
|---|---|
| **P1, now** | In KEV, or `reachable` with High or Critical severity |
| **P2, this cycle** | High or Critical and `unknown`, or `reachable` with lower severity |
| **P3, routine** | `not reachable`, or Low or Medium and `unknown` |

Reachability sets the order, not whether to fix. If a compatible fix exists, apply it even for P3.

Also report as CWE-1104: packages that are deprecated, archived, or past end of life, and packages with a vulnerability and no fixed version.

### 4. Fix

Show the plan (package, from, to, vulnerabilities closed, breaking risk) before editing. One upgrade often closes many findings, so group by the direct dependency to change. Get the project's tests passing before the first change, or record what already fails.

Choose the first case that fits:

1. **A compatible fix exists.** Upgrade the direct dependency to the lowest version that closes all its findings, and let the package manager rewrite the lockfile. For a transitive package, first refresh it within the range its parent allows, then try a newer parent.
2. **The parent does not allow the fixed version yet.** Pin the transitive package: `overrides` (npm, pnpm), `resolutions` (Yarn), `dependencyManagement` (Maven), `constraints` (Gradle), `constraint-dependencies` (uv), `go get module@version`, `cargo update -p <crate> --precise <version>`, central transitive pinning (NuGet). Leave a note with the advisory ID and when to remove it. An override outside the parent's declared range can break it at runtime, so test that path.
3. **The fix needs a major upgrade.** Read the changelog and list the breaking changes that touch this project's calls. Do it as a separate change and ask first if it reaches beyond the dependency's own call sites.
4. **No fix, or the upgrade is blocked.** Options in order: remove the dependency if it is unused or easy to replace, switch to a maintained alternative, disable the vulnerable feature, or guard the vulnerable call with validation plus a test that fails without the guard. Patching or forking the library is the last resort. A guard lowers the risk, but the finding stays open.
5. **Accept the risk.** Only the user or their risk owner decides. Record it in the scanner's config with the ID, reason and expiry.

Before installing a new version, check that it exists in the registry, is not deprecated or yanked, and when it was published. A version only hours or days old deserves caution, because hijacked packages are usually caught in that window. If the project sets a release cooldown (such as `minimumReleaseAge`), do not switch it off globally; ask about an exception for the one package. Install with scripts disabled (`--ignore-scripts`) where the project works without them.

**Do not** delete and regenerate the lockfile, loosen version ranges, or mix refactoring into the change.

### 5. Verify

1. Run the same scan with the same flags. Compare IDs, not totals: list closed, remaining and **newly introduced** ones.
2. Check the lockfile for leftover copies. One package can be installed in several versions, and all of them must be fixed.
3. Read the lockfile diff. Every changed package should follow from the plan; explain or revert the rest.
4. Install from the lockfile (`npm ci`, `pip install -r`, `go build ./...`), then run the build and tests. If no test covers the upgraded package, say so and exercise the main call site once.

### 6. Report

Return:
1. Scan coverage: each manifest, the tool and version, the package count, and anything **not scanned** and why.
2. A findings table: `ID | CWE | package, version | fixed in | path (direct or via) | runs in | reachability and evidence | KEV, EPSS | priority | status: fixed / mitigated / accepted / open`.
3. What changed: package, from, to, IDs closed, and test results before and after.
4. What stays open, with the reason and the decision needed from the user.
5. Recommendations, one line each and only where missing: a lockfile in version control, a scheduled scan (new advisories appear without any code change), an update bot, an SBOM (CycloneDX or SPDX) generated per release, a named owner for alerts.

Do not claim the project is free of vulnerable components. Say which databases were checked, on which date, and that a scan finds only published vulnerabilities.
