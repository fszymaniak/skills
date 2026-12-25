"""Render blog notes as one self-contained HTML page: no external files, scripts or fonts.

Used by notes.py. Supports the Markdown that the notes use: headings, paragraphs, bold,
italic, code, links, images, quotes, tables, fenced code and nested lists. Everything
else, raw HTML included, is shown as plain text.
"""
import base64
import re
from html import escape

TYPES = {".svg": "svg+xml", ".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".gif": "gif", ".webp": "webp"}
ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
RULE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
CSS = """
:root{color-scheme:light dark;--bg:#fff;--ink:#10253a;--mut:#4b6076;--line:#c9d6e3;--link:#0f4c8a;--tint:#e3eefa}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#0a2038;--ink:#e6f0fa;--mut:#a9c1d8;--line:#2a4a6b;--link:#8ec5f7;--tint:#12355a}}
:root[data-theme=dark]{color-scheme:dark;--bg:#0a2038;--ink:#e6f0fa;--mut:#a9c1d8;--line:#2a4a6b;--link:#8ec5f7;--tint:#12355a}
:root[data-theme=light]{color-scheme:light}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;overflow-x:hidden}
header{background:#0f3a68;color:#fff;padding:32px 20px 24px}
header>*,article{max-width:760px;margin-inline:auto}
h1,h2,h3,h4{line-height:1.15;margin:0}h1{font-size:clamp(30px,7vw,44px)}h2{font-size:clamp(26px,6vw,36px)}
h3{font-size:22px;margin-top:32px}h4{font-size:18px;margin-top:24px}
nav{margin-top:20px}nav a{display:block;color:#fff;padding:11px 0;border-top:1px solid #4d7aa8}
article{padding:40px 20px 20px}article+article{border-top:2px solid var(--line)}
a{color:var(--link)}a:focus-visible{outline:3px solid #ffd166;outline-offset:2px}
blockquote{margin:20px 0;padding:14px 18px;background:var(--tint)}blockquote p{margin:0}
ul,ol{padding-left:22px}li{margin:7px 0}
code{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.88em;background:var(--tint);padding:1px 4px;overflow-wrap:anywhere}
pre{background:var(--tint);padding:14px}pre code{padding:0;overflow-wrap:normal}
pre,.scroll{overflow-x:auto}
figure{margin:22px 0}figure img{display:block;width:100%;height:auto;margin-inline:auto}
table{border-collapse:collapse;width:100%;font-size:15px;line-height:1.4}
th,td{text-align:left;vertical-align:top;padding:8px 12px 8px 0;border-bottom:1px solid var(--line);overflow-wrap:break-word}th{color:var(--mut)}
@media(max-width:600px){figure{margin-inline:-20px}table{font-size:14px}}
"""


def image(alt, target, folder):
    path = (folder / target).resolve()
    kind = TYPES.get(path.suffix.lower())
    if re.match(r"[a-z]+:", target, re.I) or not kind or folder.resolve() not in path.parents or not path.is_file():
        return f"<p>[{escape(alt or target)}]</p>"
    data = path.read_bytes()
    size = re.search(rb'<svg[^>]*\swidth="(\d+)"', data)
    width = int(size[1]) if size else 0
    # Fit narrow drawings to a phone; let wide ones scroll instead of shrinking their text away.
    style = f"max-width:{max(width, 520)}px" + (f";min-width:{width * 4 // 5}px" if width > 560 else "")
    return (f'<figure class="scroll"><img alt="{escape(alt)}" style="{style}" '
            f'src="data:image/{kind};base64,{base64.b64encode(data).decode()}"></figure>')


def inline(text):
    held = []

    def hold(markup):
        held.append(markup)
        return f"\x00{len(held) - 1}\x00"

    def anchor(m):
        if not re.match(r"https?://", m[2]):
            return m[1]
        return hold(f'<a href="{escape(m[2])}">') + m[1] + hold("</a>")

    text = text.replace("\x00", "")
    text = re.sub(r"(`+)(.+?)\1", lambda m: hold(f"<code>{escape(m[2].strip())}</code>"), text)
    text = re.sub(r"\\([\\`*_{}\[\]()#+.!|<>~-])", lambda m: hold(escape(m[1])), text)
    text = re.sub(r"\[([^\[\]]+)\]\(([^()\s]+)\)", anchor, text)
    text = re.sub(r"<(https?://[^\s<>]+)>", lambda m: hold(f'<a href="{escape(m[1])}">{escape(m[1])}</a>'), text)
    text = re.sub(r"&(?!amp;|lt;|gt;|quot;)", "&amp;", text)  # notes.py already writes entities in titles
    text = text.replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])([*_])(?=[^\s*_])(.+?)(?<=[^\s*_])\1(?![\w*])", r"<em>\2</em>", text)
    while "\x00" in text:
        text = re.sub(r"\x00(\d+)\x00", lambda m: held[int(m[1])], text)
    return text


def cells(line):
    line = re.sub(r"^\||(?<!\\)\|$", "", line.strip())
    return [c.strip() for c in re.split(r"(?<!\\)\|", line)]


def table(rows):
    head, body = cells(rows[0]), [cells(r) for r in rows[2:]]
    out = ['<div class="scroll"><table>']
    if any(head):
        out.append("<thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead>")
    out += ["<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body]
    return "".join(out) + "</table></div>"


def items(lines):
    """Nested list from (indent, marker, text) rows."""
    base, tag = lines[0][0], "ol" if lines[0][1][0].isdigit() else "ul"
    out, n = [f"<{tag}>"], 0
    while n < len(lines):
        end = n + 1
        while end < len(lines) and lines[end][0] > base:
            end += 1
        nested = items(lines[n + 1:end]) if end > n + 1 else ""
        out.append(f"<li>{inline(lines[n][2])}{nested}</li>")
        n = end
    return "".join(out) + f"</{tag}>"


def render(text, folder):
    lines, out, n = text.splitlines(), [], 0

    def starts_block(i):
        line = lines[i]
        return (not line.strip() or FENCE.match(line) or ITEM.match(line) or line.startswith((">", "#", "!["))
                or (line.lstrip().startswith("|") and i + 1 < len(lines) and RULE.match(lines[i + 1])))

    while n < len(lines):
        line = lines[n]
        fence, head = FENCE.match(line), re.match(r"^(#{1,6})\s+(.*?)\s*#*$", line)
        pic = re.match(r"^\s*!\[([^\]]*)\]\(([^)\s]+)\)\s*$", line)
        if not line.strip() or line.lstrip().startswith("<!--"):
            n += 1
        elif fence:
            end = n + 1
            while end < len(lines) and not lines[end].strip().startswith(fence[1]):
                end += 1
            out.append(f"<pre><code>{escape(chr(10).join(lines[n + 1:end]))}</code></pre>")
            n = end + 1
        elif head:
            level = min(len(head[1]) + 1, 4)  # the page title is the only h1
            out.append(f"<h{level}>{inline(head[2])}</h{level}>")
            n += 1
        elif pic:
            out.append(image(pic[1], pic[2], folder))
            n += 1
        elif line.startswith(">"):
            end = n
            while end < len(lines) and lines[end].startswith(">"):
                end += 1
            out.append(f"<blockquote>{render(chr(10).join(re.sub('^> ?', '', x) for x in lines[n:end]), folder)}</blockquote>")
            n = end
        elif "|" in line and n + 1 < len(lines) and "|" in lines[n + 1] and RULE.match(lines[n + 1]):
            end = n + 2
            while end < len(lines) and "|" in lines[end]:
                end += 1
            out.append(table(lines[n:end]))
            n = end
        elif ITEM.match(line):
            rows = []
            while n < len(lines) and lines[n].strip():
                m = ITEM.match(lines[n])
                if m:
                    rows.append([len(m[1]), m[2], m[3]])
                elif lines[n].startswith(" "):
                    rows[-1][2] += " " + lines[n].strip()
                else:
                    break
                n += 1
            low = rows[0][0]
            out.append(items([(max(i, low), mark, t) for i, mark, t in rows]))
        else:
            end = n + 1
            while end < len(lines) and not starts_block(end):
                end += 1
            out.append(f"<p>{inline(' '.join(x.strip() for x in lines[n:end]))}</p>")
            n = end
    return "\n".join(out)


def build(notes, folder, title, lang):
    """`notes` is a list of (id, title, markdown without frontmatter)."""
    nav = "".join(f'<a href="#{escape(i)}">{escape(t)}</a>' for i, t, _ in notes)
    body = "\n".join(f'<article id="{escape(i)}">\n{render(text, folder)}\n</article>' for i, _, text in notes)
    return (f'<!DOCTYPE html>\n<html lang="{lang}"><head><meta charset="utf-8"><title>{escape(title)}</title>\n'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">\n<style>{CSS}</style></head>\n'
            f"<body><header><h1>{escape(title)}</h1><nav>{nav}</nav></header>\n<main>{body}</main></body></html>\n")
