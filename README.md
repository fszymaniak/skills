# Skills

Agent skills for security work and note taking. They follow the open [Agent Skills](https://agentskills.io) format, so they work in Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, OpenCode and other agents that read `SKILL.md`.

| Skill | What it does |
|---|---|
| [skill-audit](./skills/security/skill-audit/SKILL.md) | Audit a skill or plugin **before** you install it. BLOCK / REVIEW / PASS. |
| [security-logging](./skills/security/security-logging/SKILL.md) | Find and fix OWASP A09:2025 logging failures through one shared emitter. |
| [function-access-control](./skills/security/function-access-control/SKILL.md) | Find and fix functions that skip the permission check (OWASP A01:2025), then keep them covered with a test. |
| [vulnerable-components](./skills/security/vulnerable-components/SKILL.md) | Find, triage and fix dependencies with known vulnerabilities (OWASP A03:2025), then prove it with a rescan. |
| [xxe-prevention](./skills/security/xxe-prevention/SKILL.md) | Find and fix XML External Entity flaws (OWASP A02:2025, CWE-611) through one hardened XML factory. |
| [password-storage](./skills/security/password-storage/SKILL.md) | Find and fix plaintext, reversible and weakly hashed user passwords (OWASP A04:2025), including migration of existing records. |
| [sql-injection-prevention](./skills/security/sql-injection-prevention/SKILL.md) | Find and fix SQL injection (OWASP A05:2025, CWE-89) with bound values and allowlisted structure, then prove it with tests. |
| [hardcoded-secrets](./skills/security/hardcoded-secrets/SKILL.md) | Find secrets hard-coded in code, config and git history (OWASP A07:2025, CWE-798), move them behind one fail-closed module and plan the rotation. |
| [untrusted-components](./skills/security/untrusted-components/SKILL.md) | Find dependencies that can come from the wrong source (OWASP A08:2025): dependency confusion, typosquatting, unpinned code. Bind each one to a trusted source. |
| [error-details](./skills/security/error-details/SKILL.md) | Find and fix errors that show internals to clients (OWASP A10:2025, CWE-209) through one generic error responder. |
| [security-guardrails](./skills/security/security-guardrails/SKILL.md) | Add CI checks that stop access control and SQL injection bugs from coming back, also in code nobody has written yet. |
| [blog-notes](./skills/notes/blog-notes/SKILL.md) | Turn a blog article (link or text) into a Markdown note with a summary, a blueprint-style diagram, tags and dates, listed in an index. |

## Install

Pick **one** method per agent. Installing the same skill twice (e.g. plugin + `npx skills`) makes the agent see it twice.

### Claude Code (plugin, updates itself)

```bash
claude plugin marketplace add fszymaniak/skills
claude plugin install fszymaniak-skills@fszymaniak
```

### Any agent: `npx skills` (Codex, Cursor, Gemini CLI, GitHub Copilot, OpenCode, Claude Code and ~75 more)

Uses the [`skills` CLI](https://github.com/vercel-labs/skills) (Node.js >= 22.20). It detects installed agents and asks which ones to target.

```bash
npx skills@latest add fszymaniak/skills                 # interactive, current project
npx skills@latest add fszymaniak/skills -g              # user-wide instead of this project
npx skills@latest add fszymaniak/skills --skill skill-audit -a codex cursor -y   # non-interactive
npx skills@latest update                                # pull new versions later
```

Common `-a` values: `claude-code`, `codex`, `cursor`, `gemini-cli`, `github-copilot`, `opencode`, `windsurf`, `cline`, `amp`. Full list: [supported agents](https://github.com/vercel-labs/skills/blob/main/docs/agents.md).

### Gemini CLI (native installer)

```bash
gemini skills install https://github.com/fszymaniak/skills.git --path skills/security
gemini skills install https://github.com/fszymaniak/skills.git --path skills/notes
```

### Manual copy

Every skill is a plain folder with a `SKILL.md`. Copy the whole folder (keep `scripts/` and `references/`) into the agent's skills directory:

```bash
git clone --depth 1 https://github.com/fszymaniak/skills /tmp/fs-skills
mkdir -p ~/.agents/skills                                     # or a path from the table below
for d in /tmp/fs-skills/skills/*/*/; do cp -R "${d%/}" ~/.agents/skills/; done
```

`.agents/skills/` is the shared location read by Codex, Cursor, Gemini CLI, GitHub Copilot and OpenCode, so one copy there covers all of them.

| Agent | Project directory | User directory | Docs |
|---|---|---|---|
| Claude Code | `.claude/skills/` | `~/.claude/skills/` | [link](https://code.claude.com/docs/en/skills) |
| Codex | `.agents/skills/` | `~/.agents/skills/` | [link](https://developers.openai.com/codex/skills) |
| Cursor | `.cursor/skills/` or `.agents/skills/` | `~/.cursor/skills/` or `~/.agents/skills/` | [link](https://cursor.com/docs/context/skills) |
| Gemini CLI | `.gemini/skills/` or `.agents/skills/` | `~/.gemini/skills/` or `~/.agents/skills/` | [link](https://geminicli.com/docs/cli/skills/) |
| GitHub Copilot | `.github/skills/`, `.claude/skills/` or `.agents/skills/` | `~/.copilot/skills/` or `~/.agents/skills/` | [link](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills) |
| OpenCode | `.opencode/skills/`, `.claude/skills/` or `.agents/skills/` | `~/.config/opencode/skills/`, `~/.claude/skills/` or `~/.agents/skills/` | [link](https://opencode.ai/docs/skills) |

Claude Code is the only one above that does **not** read `.agents/skills/`.

### Local development (symlinks, `git pull` updates)

```bash
git clone https://github.com/fszymaniak/skills && cd skills
./scripts/link-skills.sh                    # Claude Code (~/.claude/skills)
./scripts/link-skills.sh ~/.agents/skills   # Codex, Cursor, Gemini CLI, Copilot, OpenCode
```

## Layout

```
.claude-plugin/
  marketplace.json   # makes this repo a Claude Code marketplace
  plugin.json        # one plugin, lists every skill path
skills/
  <category>/
    README.md        # one line per skill
    <skill-name>/
      SKILL.md       # frontmatter: name, description
      scripts/       # optional helpers the skill runs
      references/    # optional detail the skill reads on demand
tests/               # unit tests for the scripts that skills ship
evals/               # does a skill beat the model alone? see evals/README.md
scripts/             # repo tooling (frontmatter check, local linking)
```

## Adding a skill

1. Create `skills/<category>/<name>/SKILL.md` with `name` and `description` in the frontmatter.
2. Add its path to `.claude-plugin/plugin.json` and a line to the category `README.md`.
3. Bump `version` in both `.claude-plugin/*.json`, or installed plugins will not update.
4. CI checks the frontmatter and runs `skill-audit/scripts/scan.sh` (taken from the base branch) over every skill. BLOCK fails the build, REVIEW is a warning.
5. Triaged hits go in `allow.tsv` via `./scripts/allowlist.sh`. Entries are pinned to each file's sha256, so any later edit brings the hits back for review.

## License

MIT
