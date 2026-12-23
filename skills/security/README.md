# Security

- **[skill-audit](./skill-audit/SKILL.md)**: Static security audit of an agent skill or Claude Code plugin before installing or updating it. Returns BLOCK / REVIEW / PASS with findings. Ships `scripts/scan.sh`, a deterministic pre-scan usable on its own or in CI.
- **[security-logging](./security-logging/SKILL.md)**: Audit code for OWASP A09:2025 security logging failures (CWE-778, CWE-223, CWE-117, CWE-532) and add the missing security events through one shared emitter.
- **[xxe-prevention](./xxe-prevention/SKILL.md)**: Audit code for XML External Entity flaws under OWASP A02:2025 (CWE-611, CWE-776), including XInclude, external DTDs and entity expansion, and route XML parsing through one hardened factory.
