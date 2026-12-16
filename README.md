# Skills

Agent skills I use for security work in Claude Code (and any agent that reads `SKILL.md`).

| Skill | What it does |
|---|---|
| [skill-audit](./skills/security/skill-audit/SKILL.md) | Audit a skill or plugin **before** you install it. BLOCK / REVIEW / PASS. |
| [security-logging](./skills/security/security-logging/SKILL.md) | Find and fix OWASP A09:2025 logging failures through one shared emitter. |

## Install

Pick one per agent. Installing both ways gives you every skill twice.

<details>
<summary><strong>Claude Code</strong> (plugin, updates itself)</summary>

```bash
claude plugin marketplace add fszymaniak/skills
claude plugin install fszymaniak-skills@fszymaniak
```

</details>

<details>
<summary><strong>Any other agent, or editable copies</strong></summary>

```bash
npx skills@latest add fszymaniak/skills
```

</details>

<details>
<summary><strong>Local development</strong> (symlinks, `git pull` updates)</summary>

```bash
git clone https://github.com/fszymaniak/skills && cd skills
./scripts/link-skills.sh
```

</details>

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
