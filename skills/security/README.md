# Security

- **[skill-audit](./skill-audit/SKILL.md)**: Static security audit of an agent skill or Claude Code plugin before installing or updating it. Returns BLOCK / REVIEW / PASS with findings. Ships `scripts/scan.sh`, a deterministic pre-scan usable on its own or in CI.
- **[security-logging](./security-logging/SKILL.md)**: Audit code for OWASP A09:2025 security logging failures (CWE-778, CWE-223, CWE-117, CWE-532) and add the missing security events through one shared emitter.
- **[function-access-control](./function-access-control/SKILL.md)**: Audit code for missing function level access control (OWASP A01:2025, API5:2023, CWE-862, CWE-280) and fix it with deny by default, one shared guard and a route coverage test.
- **[vulnerable-components](./vulnerable-components/SKILL.md)**: Find third-party dependencies with known vulnerabilities (OWASP A03:2025, CWE-1395, CWE-1104), triage them by reachability and exploitation, apply the smallest safe upgrade and verify it with a rescan.
- **[xxe-prevention](./xxe-prevention/SKILL.md)**: Audit code for XML External Entity flaws under OWASP A02:2025 (CWE-611, CWE-776), including XInclude, external DTDs and entity expansion, and route XML parsing through one hardened factory.
- **[untrusted-components](./untrusted-components/SKILL.md)**: Audit where third-party code comes from (OWASP A08:2025, CWE-829), including dependency confusion, typosquatting, git and URL dependencies, missing integrity checks and remote scripts, then bind every component to a trusted source and prove it with a local two-registry test.
