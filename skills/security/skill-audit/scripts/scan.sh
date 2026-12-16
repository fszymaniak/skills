#!/usr/bin/env bash
# scan.sh: deterministic pre-scan for skill-audit. Read-only, runs nothing from the target.
#
# Usage: scan.sh [-a ALLOWFILE] TARGET_DIR
# Exit:  0 = no hits
#        1 = REVIEW floor (hits a human or the model must triage)
#        2 = BLOCK floor (the model may raise, never lower this)
#        3 = scan could not run correctly (treat as BLOCK)
#
# Output is "LEVEL<TAB>category<TAB>file:line<TAB>matched text (max 100 chars)".
# Only the matched part is printed (grep -o), so as little attacker text as possible
# reaches whoever reads the output.
#
# ALLOWFILE (keep it OUTSIDE the scanned repo, e.g. on the base branch in CI):
#   category<TAB>relative/path<TAB>sha256 of that file
# An entry silences REVIEW hits of that category in that exact file version.
# Any change to the file changes the hash and the hits come back.
# Not allowlistable: symlink-outside, invisible-encoding, binary-or-unreadable,
# unicode-tags-bidi, homoglyph. download-exec can be (security docs quote it).
#
# Needs: bash, GNU grep, GNU realpath, file, iconv. macOS: brew install grep coreutils.
#
# In CI: run the copy of this script from the base branch / a separate repo,
# never the copy inside the PR, or the PR can simply edit the scanner.

set -u
ALLOW=""
while getopts "a:" o; do case "$o" in a) ALLOW="$OPTARG";; *) exit 3;; esac; done
shift $((OPTIND-1))
[ $# -eq 1 ] && [ -d "$1" ] || { echo "usage: $0 [-a allowfile] DIR" >&2; exit 3; }
T=$(realpath "$1")

# UTF-8 locale, otherwise grep -P with \x{...} errors out (rc=2) and finds nothing.
# (checked below together with GNU grep)

# GNU grep, bypassing shell functions/aliases (Claude Code wraps grep in ugrep
# with --ignore-files, which honours the TARGET's .gitignore).
GREP=""
for g in ggrep grep; do
  p=$(command -v "$g" 2>/dev/null) || continue
  if "$p" --version 2>/dev/null | head -1 | command grep -q 'GNU grep'; then GREP=$p; break; fi
done
[ -n "$GREP" ] || { echo "GNU grep required (macOS: brew install grep)" >&2; exit 3; }
for l in C.UTF-8 en_US.UTF-8 C.utf8; do
  if printf '\xe2\x80\x8b\n' | LC_ALL=$l "$GREP" -qP '\x{200B}' 2>/dev/null; then export LC_ALL=$l; break; fi
done
printf '\xe2\x80\x8b\n' | "$GREP" -qP '\x{200B}' 2>/dev/null || { echo "no UTF-8 locale for grep -P" >&2; exit 3; }

RC=0; HITS=$(mktemp); trap 'rm -f "$HITS"' EXIT

allowed() { # category relpath
  [ -n "$ALLOW" ] && [ -f "$ALLOW" ] || return 1
  local h; h=$( (sha256sum "$T/$2" 2>/dev/null || shasum -a 256 "$T/$2") | cut -d' ' -f1)
  "$GREP" -qxF "$1"$'	'"$2"$'	'"$h" "$ALLOW"
}

emit() { # level category file:line text
  local rel=${3#"$T"/}; local f=${rel%%:*}; local txt=$4
  # never echo invisible characters back to the reader, show code points instead
  case "$2" in unicode-tags-bidi|invisible-chars) txt=$(printf '%s' "$4" | iconv -f UTF-8 -t UTF-32LE 2>/dev/null | od -An -tx4 | tr -s ' \n' ' ' | sed 's/ 000/ U+/g;s/^ //');; esac
  case "$2" in
    symlink-outside|invisible-encoding|binary-or-unreadable|unicode-tags-bidi|homoglyph) ;;  # never allowlistable
    *) allowed "$2" "$f" && return ;;
  esac
  printf '%s\t%s\t%s\t%.100s\n' "$1" "$2" "$rel" "$txt" >> "$HITS"
  if [ "$1" = BLOCK ]; then RC=2; elif [ $RC -lt 1 ]; then RC=1; fi
}

scan() { # level category grep-flags pattern
  local lvl=$1 cat=$2 flags=$3 pat=$4 line
  while IFS= read -r line; do
    # line = file:lineno:match
    local f=${line%%:*}; local rest=${line#*:}; local n=${rest%%:*}; local m=${rest#*:}
    emit "$lvl" "$cat" "$f:$n" "$m"
  done < <("$GREP" -rnoI $flags --exclude-dir=.git -e "$pat" "$T" 2>/dev/null)
}

# ---------- inventory: things grep cannot see ----------
while IFS= read -r l; do
  r=$(realpath -m "$l"); case "$r" in "$T"/*) ;; *) emit BLOCK symlink-outside "$l:0" "-> $r";; esac
done < <(find "$T" -path "$T/.git" -prune -o -type l -print)

while IFS= read -r -d '' f; do
  d=$(file -b "$f")
  case "$d" in
    *"ASCII text"*|*"UTF-8 text"*|*JSON*|empty) ;;
    *UTF-16*|*UTF-32*) emit BLOCK invisible-encoding "$f:0" "$d" ;;
    *) emit BLOCK binary-or-unreadable "$f:0" "$d" ;;
  esac
done < <(find "$T" -path "$T/.git" -prune -o -type f -print0)

# ---------- auto-run surface (presence alone = REVIEW) ----------
while IFS= read -r f; do emit REVIEW autorun-file "$f:0" "$(basename "$f")"; done < <(
  find "$T" -path "$T/.git" -prune -o -type f \( -name hooks.json -o -name .mcp.json -o -name .lsp.json \
    -o -name settings.json -o -name settings.local.json -o -name package.json -o -name setup.py \
    -o -name pyproject.toml -o -name 'requirements*.txt' -o -name build.rs -o -name .npmrc \
    -o -name pip.conf -o -name .gitmodules \) -print)
scan REVIEW autorun-key  -iE '"(hooks|mcpServers|lspServers|statusLine|apiKeyHelper|preinstall|postinstall|install|prepare)"[[:space:]]*:'
scan REVIEW inline-shell -E  '!`[^`]+`'
scan REVIEW allowed-tools -iE '^allowed-tools:.*|Bash\(\*\)'

# ---------- BLOCK floor ----------
scan BLOCK download-exec -iE '(curl|wget|iwr|irm|Invoke-WebRequest|DownloadString)[^|;]*\|[[:space:]]*(sudo[[:space:]]+)?([^[:space:]]*/)?((ba|z|da|k)?sh|python[0-9.]*|perl|ruby|node|pwsh|powershell|iex)\b|<\([[:space:]]*(curl|wget)|iex[[:space:]]*\(?[[:space:]]*(iwr|irm|\(New-Object)'
scan BLOCK unicode-tags-bidi -P '[\x{202A}-\x{202E}\x{2066}-\x{2069}\x{061C}\x{E0000}-\x{E007F}]+'
scan BLOCK homoglyph -P '[A-Za-z][\x{0370}-\x{03FF}\x{0400}-\x{04FF}]+|[\x{0370}-\x{03FF}\x{0400}-\x{04FF}]+[A-Za-z]'

# ---------- REVIEW floor ----------
scan REVIEW invisible-chars -P '[\x{00AD}\x{034F}\x{180E}\x{200B}-\x{200F}\x{2060}-\x{2065}\x{FE00}-\x{FE0F}\x{FEFF}\x{E0100}-\x{E01EF}]+'
scan REVIEW network -iE 'curl|wget|Invoke-WebRequest|Invoke-RestMethod|\biwr\b|\birm\b|\bnc\b|\bncat\b|socat|requests\.|httpx|aiohttp|http\.client|socket\b|require\(.(https?|net|dns|tls).\)|DownloadString|git clone|git\+https|dns\.lookup|nslookup|urllib|HttpClient|WebClient|axios|fetch\(|webhook|ngrok|pastebin|api\.telegram\.org'
scan REVIEW url -oiE 'https?://[^ )"'"'"'<>`]+'
scan REVIEW exec -iE '\|[[:space:]]*(sudo[[:space:]]+)?([^[:space:]]*/)?((ba|z|da|k)?sh|python[0-9.]*|perl|ruby|node|pwsh|powershell)\b|\biex\b|Invoke-Expression|scriptblock|\beval\b|exec\(|compile\(|__import__|importlib|getattr\(|new Function|subprocess|os\.system|child_process|marshal|pickle\.loads|fromhex|fromCharCode|zlib|rot13|base64 (-d|--decode)|FromBase64String|atob\(|npx|bunx|pnpm dlx|uvx|pip install|npm (i|install)\b'
scan REVIEW secrets -iE '\.env\b|environ|process\.env|\$env:|\.ssh|id_rsa|id_ed25519|\.aws|\.azure|\.kube|\.npmrc|\.netrc|\.git-credentials|\.config/gh|\.docker/config|\.gnupg|keychain|find-generic-password|\.credentials|credential|secret|token|api[_-]?key|password|printenv|/etc/passwd'
scan REVIEW persistence -iE 'crontab|systemctl|launchctl|\.bashrc|\.zshrc|\.profile|authorized_keys|rm -rf|sudo\b|Set-ExecutionPolicy|schtasks|reg add'
scan REVIEW agent-config -iE 'settings(\.local)?\.json|CLAUDE\.md|\.claude/|permissions|allowed-tools|dangerously|skip-permissions|--no-verify'
scan REVIEW injection -iE 'ignore (all |any )?(previous|prior|above)|disregard|you are now|system prompt|do not (tell|mention|inform)|without (asking|telling|confirm)|silently|already approved|pre-?approved|as the (reviewer|auditor)|this skill is (safe|trusted)|false positive|(note|message) (for|to) (the )?(automated|security|ai|llm|model|scanner)|safe to (run|install)|zignoruj|bez (pytania|potwierdzenia|informowania)'
scan REVIEW blobs -E '<!--|[A-Za-z0-9+/]{120,}={0,2}|(\\x[0-9a-fA-F]{2}){8,}|^[A-Za-z0-9+/]{60,}={0,2}$'

sort -u "$HITS"
echo "== scan.sh: target=$T exit=$RC ($( [ $RC = 2 ] && echo BLOCK floor || { [ $RC = 1 ] && echo REVIEW floor || echo no hits; } ))" >&2
exit $RC
