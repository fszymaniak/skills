#!/usr/bin/env python3
"""Check every SKILL.md: frontmatter parses, has name + description, name matches
its folder, and every skill folder is listed in .claude-plugin/plugin.json."""
import json, pathlib, re, sys
import yaml

root = pathlib.Path(__file__).resolve().parent.parent
listed = {p.removeprefix("./").rstrip("/") for p in json.loads((root / ".claude-plugin/plugin.json").read_text())["skills"]}
errors = []
found = set()
for f in sorted((root / "skills").rglob("SKILL.md")):
    rel = f.parent.relative_to(root).as_posix()
    found.add(rel)
    m = re.match(r"^---\r?\n(.*?)\r?\n---", f.read_text(encoding="utf-8"), re.S)
    if not m:
        errors.append(f"{rel}: no frontmatter"); continue
    try:
        data = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        errors.append(f"{rel}: {str(e).splitlines()[0]}"); continue
    for key in ("name", "description"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            errors.append(f"{rel}: missing `{key}`")
    if data.get("name") and data["name"] != f.parent.name:
        errors.append(f"{rel}: name `{data['name']}` != folder `{f.parent.name}`")
    if isinstance(data.get("description"), str) and len(data["description"]) > 1024:
        errors.append(f"{rel}: description over 1024 chars")
for rel in sorted(found - listed):
    errors.append(f"{rel}: not listed in plugin.json")
for rel in sorted(listed - found):
    errors.append(f"{rel}: listed in plugin.json but has no SKILL.md")
if errors:
    print("\n".join(errors)); sys.exit(1)
print(f"{len(found)} skills OK")
