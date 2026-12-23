#!/usr/bin/env python3
"""List places where a credential may be hard-coded, without printing its value.

Usage: python3 -I find_candidates.py [DIR]

Complements a secret scanner: scanners key on token formats and entropy, this
keys on names and code shapes (fallback defaults, comparisons, URLs, crypto calls).

Output, tab separated: file:line, kind, name, shape, group, git, note
  shape  length and character classes of the value, never the value itself
  group  same letters = same value. Salted per run, so not comparable across runs
  git    tracked, untracked or ignored; "-" outside a git repository

Reads only. No network. Exit: 0 no candidates, 1 candidates, 2 error.
A candidate is a line to read, not a finding.
"""
import hashlib
import os
import re
import subprocess
import sys

SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", "target", ".venv", "venv",
             "__pycache__", ".terraform", ".gradle", ".tox", ".next"}
SKIP_FILES = re.compile(r"(\.min\.js|\.map|\.svg|\.lock|go\.sum|package-lock\.json|pnpm-lock\.yaml)$", re.I)
CONFIG = re.compile(r"(^|/)(\.env[^/]*|[^/]*\.(env|ya?ml|properties|ini|cfg|conf|toml|tfvars|npmrc|pypirc|netrc)|Dockerfile[^/]*|"
                    r"\.npmrc|\.pypirc|\.netrc|credentials)$", re.I)
MAX_BYTES = 1_000_000

WORD = (r"pass(?:word|wd|phrase|code)?|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|"
        r"signing[_-]?key|encryption[_-]?key|secret[_-]?key|master[_-]?key|account[_-]?key|jwt[_-]?key|"
        r"aes[_-]?key|hmac[_-]?key|credentials?|pepper|webhook[_-]?url|conn(?:ection)?[_-]?str(?:ing)?")
NAME = rf"(?<![\w.\-])[\w.\-]{{0,60}}?(?:{WORD})[\w\-]{{0,60}}"
# (?<!\\) keeps an escaped quote from ending the literal
STR = r"""[brfuBRFU@$]{0,2}(?P<q>["'`])(?P<v>(?:(?!(?P=q)).){1,400}?)(?<!\\)(?P=q)"""

PATTERNS = [
    ("private-key", re.compile(r"(?P<v>-----BEGIN (?:[A-Z]+ )*PRIVATE KEY(?: BLOCK)?-----)")),
    ("url-credentials", re.compile(r"(?P<name>[a-zA-Z][\w+.\-]*)://[^\s:/@\"'<>]*:(?P<v>[^\s@/\"'<>]+)@")),
    ("fallback", re.compile(
        rf"""(?:getenv|environ\.get|env\.fetch|getProperty|GetEnvironmentVariable|config\.get|env)\(\s*["'](?P<name>{NAME})["']\s*,\s*{STR}""", re.I)),
    ("fallback", re.compile(rf"(?P<name>{NAME})[\"'\])]*\s*(?:\?\?|\|\||\bor\b|\?:)\s*{STR}", re.I)),
    ("fallback", re.compile(rf"\$\{{(?P<name>{NAME})(?::-|:=|:|-)(?P<v>[^}}\s]+)\}}", re.I)),
    ("comparison", re.compile(rf"(?P<name>{NAME})[\"'\])]*\s*(?:===?|!==?|\.equals\()\s*{STR}", re.I)),
    ("comparison", re.compile(rf"{STR}\s*(?:===?|!==?|\.equals\()\s*\(?(?P<name>{NAME})", re.I)),
    ("key-bytes", re.compile(
        r"(?P<name>\b(?:\w*_)?(?:key|iv|nonce|salt|secret|seed)\b)[^=\n]{0,20}=[^{(\n]*?[\[{(]+(?P<v>\s*(?:\(byte\)\s*)?(?:0x[0-9a-f]{1,2}|\d{1,3})\s*,[^\])}]*)", re.I)),
    ("key-literal", re.compile(rf"\b(?P<name>(?:\w*_)?(?:iv|nonce))\s*(?::\s*\w+\s*)?=\s*{STR}", re.I)),
    ("assignment", re.compile(rf"(?P<name>{NAME})[\"'\])]*(?:\s*:\s*[\w<>\[\]?|. ]+?)?\s*(?::=|=>|=|:)\s*(?:new \w+\(|\w*\(\s*)?{STR}", re.I)),
    ("connection-string", re.compile(r"(?:^|;)[^;=\"']*?\b(?P<name>password|pwd|accountkey|sharedaccesskey)\s*=\s*(?P<v>[^;\"'\s]+)(?=;|[\"']|$)", re.I)),
    ("setter", re.compile(rf"(?P<name>(?:set|with|use)_?\w*(?:{WORD})\w*)\((?:\s*[\"'][^\"']*[\"']\s*,)?\s*{STR}", re.I)),
    ("xml-value", re.compile(rf"[\"'](?P<name>{NAME})[\"']\s+value\s*=\s*{STR}", re.I)),
    ("xml-value", re.compile(rf"<(?P<name>{NAME})>\s*(?P<v>[^<\s][^<]*?)\s*</", re.I)),
    ("command-line", re.compile(r"(?P<name>Authorization:\s*(?:Bearer|Basic|Token))\s+(?P<v>[\w.+/=\-]{8,})", re.I)),
    ("command-line", re.compile(r"\b(?P<name>mysql\w*|mariadb\w*)\b[^|;]*\s-p(?P<v>[^\s\"']+)")),
    ("argument", re.compile(rf"[\"'](?P<name>{NAME})[\"']\s*,\s*{STR}", re.I)),
]
CONFIG_PATTERNS = [
    ("docker-env", re.compile(rf"^\s*(?:ENV|ARG)\s+(?:\S+=\S*\s+)*(?P<name>{NAME})[= ]\s*[\"']?(?P<v>[^\s\"'].*?)[\"']?\s*$", re.I)),
    ("config-value", re.compile(rf"^\s*(?:export\s+|-\s*)?(?P<name>{NAME}|_authToken|\S*:_authToken)\s*[=:]\s*[\"']?(?P<v>[^\s\"'#].*?)[\"']?\s*(?:#.*)?$", re.I)),
]
# base64_decode("...") and similar: the literal is assigned or compared under any name
DECODE = ("decoded-literal", re.compile(rf"(?P<name>b64decode|base64_decode|atob|FromBase64String|getDecoder\(\)\.decode|fromhex|unhexlify)\(\s*{STR}", re.I))
CRYPTO = re.compile(r"\b(?:jwt\.(?:encode|decode|sign|verify)|hmac\.new|createHmac|createCipheriv|createDecipheriv|SecretKeySpec|IvParameterSpec|"
                    r"Fernet|algorithms\.AES|AES\.new|SigningKey|SymmetricSecurityKey|signWith|HMAC\w*|PBEKeySpec)\s*\(", re.I)
LITERAL = re.compile(STR)
# Literals in a crypto call that are not key material: lookups, object keys and values, algorithm and encoding names
NOT_KEY_BEFORE = re.compile(r"(?:\[|:\s*|(?:getenv|get|env|getProperty|fetch|require|read)\(\s*)$", re.I)
NOT_KEY_VALUE = re.compile(r"(?:[HREP]S\d{3}|EdDSA|none|Hmac\w+|sha-?\d+|md5|AES.*|aes-.*|utf-?8|hex|base64|ascii|latin-?1)$", re.I)
BUNDLED = re.compile(r"\b(?:NEXT_PUBLIC|VITE|REACT_APP|NUXT_PUBLIC|EXPO_PUBLIC|GATSBY|PUBLIC)_\w*(?:SECRET|PASSWORD|TOKEN|PRIVATE|KEY)\w*")

# Cheap test that every line must pass before the patterns above run
PREFILTER = re.compile(rf"{WORD}|Authorization|mysql|mariadb|://[^\s/]*@|PRIVATE KEY|jwt\.|hmac|cipher|KeySpec|ParameterSpec|Fernet|\bAES\b|algorithms\.|Signing|SymmetricSecurityKey|signWith|"
                       r"(?:key|iv|nonce|salt|seed)\b.{0,20}=|b64decode|base64_decode|atob|Base64String|\.decode\(|fromhex|unhexlify|_KEY", re.I)

REFERENCE = re.compile(r"^(?:\$\{?[\w.:\-]+\}?|\$\{\{.*\}\}|\$\(.*\)|<%.*%>|\{\{.*\}\}|%[\w]+%|!.*|(?:var|local|data|module|secrets|env|process\.env|os\.environ)\.?[\w.\[\]\"'()]*|"
                       r"null|none|nil|true|false|undefined|[\[{|>]-?|\d{1,4})$", re.I)
PLACEHOLDER = re.compile(r"change[_-]?me|example|placeholder|your[_-]|xxxx|\*{3,}|dummy|<[^>]+>|todo|replace|not[_-]?set|insert", re.I)
TESTPATH = re.compile(r"(^|/)(tests?|__tests__|spec|fixtures|testdata|examples?|docs?)(/|$)|[._-](test|spec)\.|\.(example|sample|template|dist)$|\.md$", re.I)
SALT = os.urandom(16)
groups = {}


def group(value):
    digest = hashlib.sha256(SALT + value.encode("utf-8", "replace")).digest()
    if digest not in groups:
        n, label = len(groups), ""
        while True:
            label = chr(65 + n % 26) + label
            n = n // 26 - 1
            if n < 0:
                break
        groups[digest] = label
    return groups[digest]


def shape(value):
    classes = [c for c, p in (("a", "[a-z]"), ("A", "[A-Z]"), ("9", r"\d"), ("#", r"[^\w\s]"), ("space", r"\s")) if re.search(p, value)]
    return f"{len(value)}:{''.join(classes) or '_'}"


def git(root, *args):
    r = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, errors="replace")
    return set(filter(None, r.stdout.split("\0"))) if r.returncode == 0 else None


def scan_line(line, is_config):
    """Matches of one line; a name that is part of a matched value is masked too."""
    found = list(match_line(line, is_config))
    values = [v for _, _, v in found if v]
    return [(k, "(masked)" if any(n in v for v in values) else n, v) for k, n, v in found]


def match_line(line, is_config):
    """Yield (kind, name, value) once per distinct value, most specific kind first."""
    if not PREFILTER.search(line):
        return
    seen = set()
    for kind, rx in PATTERNS + [DECODE] + (CONFIG_PATTERNS if is_config else []):
        for m in rx.finditer(line):
            value = m.group("v").strip()
            name = m.groupdict().get("name") or "-"
            if not value or value in seen or name.lower() in ("secretname", "secretkeyref") or REFERENCE.match(value) or value.lower() == name.lower():
                continue
            if any(value in s or s in value for s in seen):
                continue
            seen.add(value)
            yield kind, name, value
    call = CRYPTO.search(line)
    for m in LITERAL.finditer(line, call.end()) if call else ():
        value = m.group("v")
        if (value in seen or NOT_KEY_VALUE.match(value) or NOT_KEY_BEFORE.search(line[:m.start()])
                or re.match(r"\s*:", line[m.end():])):
            continue
        seen.add(value)
        yield "crypto-call", call.group(0).rstrip("( "), value
    m = BUNDLED.search(line)
    if m:
        yield "client-bundled", m.group(0), None


def main():
    if len(sys.argv) > 2 or (len(sys.argv) == 2 and sys.argv[1].startswith("-")):
        print(__doc__, file=sys.stderr)
        return 2
    root = sys.argv[1] if len(sys.argv) == 2 else "."
    if not os.path.isdir(root):
        print(f"error: not a directory: {root}", file=sys.stderr)
        return 2
    tracked = git(root, "ls-files", "-z")
    ignored = git(root, "ls-files", "-z", "--others", "--ignored", "--exclude-standard") or set()
    hits = scanned = 0
    skipped = []
    for base, dirs, files in os.walk(root):
        # A tracked "build" or "vendor" directory is part of the repository: keep it.
        rel_base = os.path.relpath(base, root)
        dirs[:] = sorted(d for d in dirs if d != ".git" and not (d in SKIP_DIRS and not any(
            t.startswith(os.path.normpath(os.path.join(rel_base, d)).replace(os.sep, "/") + "/") for t in (tracked or ()))))
        for f in sorted(files):
            path = os.path.join(base, f)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if SKIP_FILES.search(f) or os.path.islink(path):
                continue
            try:
                if os.path.getsize(path) > MAX_BYTES:
                    skipped.append(f"{rel} (over 1 MB)")
                    continue
                with open(path, "rb") as fh:
                    raw = fh.read()
            except OSError as e:
                skipped.append(f"{rel} ({e.strerror})")
                continue
            if b"\0" in raw:
                skipped.append(f"{rel} (binary)")
                continue
            scanned += 1
            state = "-" if tracked is None else "tracked" if rel in tracked else "ignored" if rel in ignored else "untracked"
            is_config = bool(CONFIG.search(rel))
            for n, line in enumerate(raw.decode("utf-8", "replace").splitlines(), 1):
                for kind, name, value in scan_line(line[:4000], is_config):
                    notes = [t for t, on in (("placeholder?", value and PLACEHOLDER.search(value)), ("test/docs path", TESTPATH.search(rel))) if on]
                    cols = (f"{rel}:{n}", kind, name[-60:], shape(value) if value else "-", group(value) if value else "-", state, ", ".join(notes))
                    print("\t".join(cols))
                    hits += 1
    print(f"{hits} candidates in {scanned} text files", file=sys.stderr)
    if skipped:
        print(f"not scanned: {len(skipped)}: " + "; ".join(skipped[:20]) + (" ..." if len(skipped) > 20 else ""), file=sys.stderr)
    if scanned == 0:
        print("error: no text files scanned", file=sys.stderr)
        return 2
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
