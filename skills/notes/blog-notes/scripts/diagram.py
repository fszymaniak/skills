#!/usr/bin/env python3
"""Draw a flow or sequence diagram as a standalone SVG in a technical-drawing style.

    python3 diagram.py spec.json out.svg [--theme blueprint|paper]

Spec (JSON):
{
  "title": "Write path",                       required, goes in the title block
  "source": "Example Blog",                    optional, title block
  "date": "2026-01-31",                        optional, title block
  "direction": "auto" | "down" | "right",      optional, default auto
  "nodes": [{"id": "a", "label": "Client", "note": "small text", "kind": "box"}],
  "edges": [{"from": "a", "to": "b", "label": "POST", "dashed": false}]
}
kind: box (default), store (data at rest), external (outside the system),
accent (the one thing to look at).

For messages between a few parties, in time order:
{
  "type": "sequence", "title": "...", "source": "...", "date": "...",
  "actors": [{"id": "a", "label": "Client", "note": "small text"}],
  "messages": [{"from": "a", "to": "b", "label": "POST", "dashed": false},
               {"over": ["a", "b"], "note": "what is now true"}]
}
Standard library only.
"""
import argparse
import json
import random
import sys
import unicodedata
from html import escape

THEMES = {
    "blueprint": {"bg": "#0f3a68", "minor": "#1a4778", "major": "#245387", "line": "#d6e8fb",
                  "text": "#ffffff", "muted": "#b4d0ec", "fill": "#134374", "accent": "#ffd166"},
    "paper": {"bg": "#fbfaf6", "minor": "#f1eee4", "major": "#e5e0d1", "line": "#2f3e4e",
              "text": "#17212b", "muted": "#55626f", "fill": "#ffffff", "accent": "#b3401f"},
}
KINDS = ("box", "store", "external", "accent")
FONT = "ui-monospace, 'SF Mono', Menlo, Consolas, 'DejaVu Sans Mono', monospace"
LABEL_SIZE, NOTE_SIZE, EDGE_SIZE = 14, 11.5, 11.5
NODE_CHARS, EDGE_CHARS = 21, 18
NODE_W, PAD, MARGIN = 208, 14, 44
LANE, GAP_END, SEP = 14, 16, 34
MAX_NODES = 14
MAX_ACTORS, MAX_MESSAGES, LANE_W = 5, 14, 128


class SpecError(ValueError):
    pass


def cells(text):
    """Width of the text in monospace cells (CJK and emoji take two)."""
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1
               for c in text)


def text_w(text, size):
    return cells(text) * size * 0.61


def wrap(text, limit):
    lines, cur = [], ""
    for word in str(text).split():
        while cells(word) > limit:
            if cur:
                lines.append(cur)
                cur = ""
            cut = 1
            while cut < len(word) and cells(word[:cut + 1]) < limit:
                cut += 1
            lines.append(word[:cut] + "-")
            word = word[cut:]
        joined = f"{cur} {word}".strip()
        if cells(joined) > limit:
            lines.append(cur)
            cur = word
        else:
            cur = joined
    return lines + ([cur] if cur else [])


def validate(spec):
    if not isinstance(spec, dict) or not str(spec.get("title", "")).strip():
        raise SpecError("spec needs a title")
    nodes, edges = spec.get("nodes") or [], spec.get("edges") or []
    if len(nodes) < 2:
        raise SpecError("a diagram needs at least 2 nodes")
    if len(nodes) > MAX_NODES:
        raise SpecError(f"{len(nodes)} nodes, limit is {MAX_NODES}: merge steps or draw two diagrams")
    ids = [n.get("id") for n in nodes]
    if None in ids or len(set(ids)) != len(ids):
        raise SpecError("every node needs its own id")
    linked = set()
    for n in nodes:
        if not str(n.get("label", "")).strip():
            raise SpecError(f"node {n['id']}: no label")
        if n.get("kind", "box") not in KINDS:
            raise SpecError(f"node {n['id']}: kind must be one of {', '.join(KINDS)}")
    for e in edges:
        for end in ("from", "to"):
            if e.get(end) not in ids:
                raise SpecError(f"edge {e}: unknown node {e.get(end)!r}")
        if e["from"] == e["to"]:
            raise SpecError(f"edge {e}: a node cannot point at itself, say it in the node's note")
        linked |= {e["from"], e["to"]}
    if set(ids) - linked:
        raise SpecError(f"nodes without any edge: {', '.join(map(str, sorted(set(ids) - linked, key=str)))}")
    if spec.get("direction", "auto") not in ("auto", "down", "right"):
        raise SpecError("direction must be auto, down or right")
    return nodes, edges


def rank_nodes(ids, edges):
    """Longest-path ranks. Edges that close a cycle are returned as reversed."""
    out = {i: [] for i in ids}
    for k, e in enumerate(edges):
        out[e["from"]].append((k, e["to"]))
    state, back, order = {}, set(), []

    def visit(i):
        state[i] = 1
        for k, j in out[i]:
            if state.get(j) == 1:
                back.add(k)
            elif j not in state:
                visit(j)
        state[i] = 2
        order.append(i)

    targets = {e["to"] for e in edges}
    for i in [i for i in ids if i not in targets] + list(ids):
        if i not in state:
            visit(i)
    rank = {i: 0 for i in ids}
    # Reverse finishing order is a topological order once back edges are flipped.
    pos = {i: n for n, i in enumerate(reversed(order))}
    links = [(e["to"], e["from"]) if k in back else (e["from"], e["to"]) for k, e in enumerate(edges)]
    for a, b in sorted(links, key=lambda p: pos[p[0]]):
        rank[b] = max(rank[b], rank[a] + 1)
    return rank, back


class Item:
    """A node, an edge label or a bend; `cross` runs along a layer, `main` across layers."""

    def __init__(self, w, h, right, node=None, label=None):
        self.w, self.h = w, h
        self.cross, self.main = (h, w) if right else (w, h)
        self.node, self.label = node, label
        self.ups, self.downs = [], []
        self.c = self.m = 0.0


def layout(nodes, edges, right):
    rank, back = rank_nodes([n["id"] for n in nodes], edges)
    step = 2 if any(e.get("label") for e in edges) else 1
    layers = [[] for _ in range(max(rank.values()) * step + 1)]
    items = {}
    busy = {n["id"]: max(sum(e[end] == n["id"] for e in edges) for end in ("from", "to")) for n in nodes}
    for n in nodes:
        lab, note = wrap(n["label"], NODE_CHARS), wrap(n.get("note", ""), NODE_CHARS + 3)
        h = 2 * PAD + 18 * len(lab) + (4 + 15 * len(note) if note else 0)
        if n.get("kind") == "store":
            h += 10
        if right:
            h = max(h, 28 + 18 * busy[n["id"]])  # room for one port per line
        it = items[n["id"]] = Item(NODE_W, h, right, node=(n, lab, note))
        layers[rank[n["id"]] * step].append(it)
    chains = []
    for k, e in enumerate(edges):
        a, b = (e["to"], e["from"]) if k in back else (e["from"], e["to"])
        lo, hi = rank[a] * step, rank[b] * step
        chain = [items[a]]
        # Put the label next to the node the arrow leaves.
        label_at = (hi - 1 if k in back else lo + 1) if e.get("label") else None
        for layer in range(lo + 1, hi):
            if layer == label_at:
                lines = wrap(e["label"], EDGE_CHARS)
                it = Item(max(text_w(t, EDGE_SIZE) for t in lines) + 12, 15 * len(lines) + 6, right, label=lines)
            else:
                it = Item(8, 8, right)
            layers[layer].append(it)
            chain.append(it)
        chain.append(items[b])
        for p, q in zip(chain, chain[1:]):
            p.downs.append(q)
            q.ups.append(p)
        chains.append(chain)

    def mean(seq, idx):
        return sum(idx[id(x)] for x in seq) / len(seq)

    def crossings():
        total = 0
        for up, low in zip(layers, layers[1:]):
            idx = {id(x): n for n, x in enumerate(low)}
            pairs = [(n, idx[id(d)]) for n, x in enumerate(up) for d in x.downs]
            total += sum(1 for i, p in enumerate(pairs) for q in pairs[i + 1:]
                         if (p[0] - q[0]) * (p[1] - q[1]) < 0)
        return total

    # Order each layer by its neighbours' average place. One start can get stuck with a
    # needless crossing, so retry from shuffled orders; the seed keeps the output repeatable.
    best, best_x = [list(layer) for layer in layers], crossings()
    shuffle = random.Random(0).shuffle
    for start in range(40):
        if not best_x:
            break
        if start:
            for layer in layers:
                shuffle(layer)
        for sweep in range(12):
            down = sweep % 2 == 0
            for n in range(1, len(layers)) if down else range(len(layers) - 2, -1, -1):
                idx = {id(x): i for i, x in enumerate(layers[n - 1 if down else n + 1])}
                own = {id(x): i for i, x in enumerate(layers[n])}
                side = (lambda x: x.ups) if down else (lambda x: x.downs)
                layers[n].sort(key=lambda x: mean(side(x), idx) if side(x) else own[id(x)])
            if crossings() < best_x:
                best, best_x = [list(layer) for layer in layers], crossings()
    layers = best

    for layer in layers:
        at = 0.0
        for x in layer:
            x.c = at + x.cross / 2
            at += x.cross + SEP
    for sweep in range(40):
        for layer in layers if sweep % 2 == 0 else reversed(layers):
            want = []
            for x in layer:
                near = (x.ups if sweep % 2 == 0 else x.downs) or x.ups + x.downs
                if sweep > 30:
                    near = x.ups + x.downs
                want.append(sum(n.c for n in near) / len(near))
            place(layer, want)
    straighten(layers, chains)
    return layers, chains, back


def straighten(layers, chains):
    """Line up the bends of a long edge wherever their neighbours leave room."""
    beside = {}
    for layer in layers:
        for n, x in enumerate(layer):
            beside[id(x)] = (layer[n - 1] if n else None, layer[n + 1] if n + 1 < len(layer) else None)
    for _ in range(6):
        for chain in chains:
            run = chain[1:-1]
            if len(run) < 2:
                continue
            lo, hi = float("-inf"), float("inf")
            for x in run:
                left, right = beside[id(x)]
                if left:
                    lo = max(lo, left.c + (left.cross + x.cross) / 2 + SEP)
                if right:
                    hi = min(hi, right.c - (right.cross + x.cross) / 2 - SEP)
            if lo <= hi:
                goal = min(max(sum(x.c for x in run) / len(run), lo), hi)
                for x in run:
                    x.c = goal


def place(layer, want):
    """Closest positions to `want` that keep the order and the spacing (merge blocks)."""
    blocks = []
    offset = 0.0
    for n, x in enumerate(layer):
        if n:
            offset += layer[n - 1].cross / 2 + SEP + x.cross / 2
        blocks.append([want[n] - offset, 1])
        while len(blocks) > 1 and blocks[-2][0] > blocks[-1][0]:
            v, c = blocks.pop()
            pv, pc = blocks[-1]
            blocks[-1] = [(pv * pc + v * c) / (pc + c), pc + c]
    n, offset = 0, 0.0
    for v, count in blocks:
        for _ in range(count):
            if n:
                offset += layer[n - 1].cross / 2 + SEP + layer[n].cross / 2
            layer[n].c = v + offset
            n += 1


def route(layers, chains):
    """Give every edge its own port and every bend its own lane, so lines never overlap."""
    segs = {n: [] for n in range(len(layers) - 1)}
    where = {id(x): n for n, layer in enumerate(layers) for x in layer}
    for k, chain in enumerate(chains):
        for p, q in zip(chain, chain[1:]):
            segs[where[id(p)]].append({"k": k, "p": p, "q": q})
    for group in segs.values():
        for end, other in (("p", "q"), ("q", "p")):
            by = {}
            for s in group:
                by.setdefault(id(s[end]), []).append(s)
            for same in by.values():
                same.sort(key=lambda s: s[other].c)
                x = same[0][end]
                gap = min(26, (x.cross - 24) / len(same)) if x.node else 0
                ports = [x.c + (n - (len(same) - 1) / 2) * gap for n in range(len(same))]
                if x.node:
                    # Slide ports towards the bend or label they lead to, so the line runs straight.
                    half, last = x.cross / 2 - 14, len(same) - 1
                    for n, s in enumerate(same):
                        if s[other].node:
                            continue
                        lo = ports[n - 1] + gap if n else x.c - half
                        hi = ports[n + 1] - gap if n < last else x.c + half
                        ports[n] = min(max(s[other].c, lo), hi) if lo <= hi else ports[n]
                for port, s in zip(ports, same):
                    s[end + "c"] = port
    main = 0.0
    for n, layer in enumerate(layers):
        depth = max(x.main for x in layer)
        for x in layer:
            x.m = main + depth / 2
        main += depth
        if n == len(layers) - 1:
            break
        bends = []
        for s in segs[n]:
            delta = s["qc"] - s["pc"]
            if abs(delta) < 7:  # straighten near misses
                if s["p"].node:
                    s["pc"] = s["qc"]
                else:
                    s["qc"] = s["pc"] if s["q"].node else s["qc"]
            if abs(s["qc"] - s["pc"]) > 0.5:
                bends.append(s)
        bends.sort(key=lambda s: (s["qc"] > s["pc"], -s["pc"] if s["qc"] > s["pc"] else s["pc"]))
        for i, s in enumerate(bends):
            s["lane"] = main + GAP_END + i * LANE
        main += 2 * GAP_END + max(0, len(bends) - 1) * LANE + (10 if layers[n + 1][0].node or bends else 0)
    paths = [[] for _ in chains]
    for n in sorted(segs):
        for s in segs[n]:
            p, q = s["p"], s["q"]
            pts = [(s["pc"], p.m + (p.main / 2 if p.node else 0))]
            if "lane" in s:
                pts += [(s["pc"], s["lane"]), (s["qc"], s["lane"])]
            pts.append((s["qc"], q.m - (q.main / 2 if q.node else 0)))
            paths[s["k"]] += pts
    return paths


def path_d(pts):
    """Orthogonal polyline with small rounded corners."""
    clean = []
    for p in pts:
        if clean and abs(p[0] - clean[-1][0]) < 0.6 and abs(p[1] - clean[-1][1]) < 0.6:
            continue
        if len(clean) > 1 and any(abs(clean[-2][a] - clean[-1][a]) < 0.6 and abs(clean[-1][a] - p[a]) < 0.6
                                  for a in (0, 1)):
            clean[-1] = p
            continue
        clean.append(p)
    d = f"M{clean[0][0]:.1f} {clean[0][1]:.1f}"
    for a, b, c in zip(clean, clean[1:], clean[2:]):
        la = abs(a[0] - b[0]) + abs(a[1] - b[1])
        lc = abs(c[0] - b[0]) + abs(c[1] - b[1])
        r = min(6, la / 2, lc / 2)
        s = [b[i] + (a[i] - b[i]) * r / la for i in (0, 1)]
        t = [b[i] + (c[i] - b[i]) * r / lc for i in (0, 1)]
        d += f"L{s[0]:.1f} {s[1]:.1f}Q{b[0]:.1f} {b[1]:.1f} {t[0]:.1f} {t[1]:.1f}"
    return d + f"L{clean[-1][0]:.1f} {clean[-1][1]:.1f}"


def text(x, y, value, size, color, anchor="middle", weight=400):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{escape(value)}</text>')


def draw_node(it, x, y, t):
    n, label, note = it.node
    kind = n.get("kind", "box")
    left, top, w, h = x - it.w / 2, y - it.h / 2, it.w, it.h
    stroke = t["accent"] if kind == "accent" else t["line"]
    style = f'fill="{t["fill"]}" stroke="{stroke}" stroke-width="{2.4 if kind == "accent" else 1.5}"'
    out = []
    if kind == "store":
        r = 7
        out.append(f'<path d="M{left:.1f} {top + r:.1f}a{w / 2:.1f} {r} 0 0 1 {w} 0v{h - 2 * r:.1f}'
                   f'a{w / 2:.1f} {r} 0 0 1 {-w} 0z" {style}/>')
        out.append(f'<path d="M{left:.1f} {top + r:.1f}a{w / 2:.1f} {r} 0 0 0 {w} 0" fill="none" '
                   f'stroke="{stroke}" stroke-width="1.5"/>')
        top += 10
        h -= 10
    else:
        dash = ' stroke-dasharray="6 4"' if kind == "external" else ""
        out.append(f'<rect x="{left:.1f}" y="{top:.1f}" width="{w}" height="{h}" {style}{dash}/>')
    block = 18 * len(label) + (4 + 15 * len(note) if note else 0)
    base = top + (h - block) / 2 + 13
    for i, line in enumerate(label):
        out.append(text(x, base + 18 * i, line, LABEL_SIZE, t["text"], weight=600))
    base += 18 * len(label) + 2
    for i, line in enumerate(note):
        out.append(text(x, base + 15 * i, line, NOTE_SIZE, t["muted"]))
    return out


def sheet(spec, t, body_w, body_h, desc):
    """Paper, grid, frame and title block. Returns (svg before, x offset, y offset, svg after)."""
    # Title block, bottom right like on a real drawing sheet.
    title = wrap(spec["title"], 38)
    meta = [m for m in (*wrap(spec.get("source", ""), 46), str(spec.get("date", ""))) if m]
    block_w = max([text_w(s, 14) for s in title] + [text_w(s, 11.5) for s in meta] + [180]) + 28
    block_h = 18 * len(title) + 16 * len(meta) + 22
    width = max(body_w + 2 * MARGIN, block_w + 2 * 16 + 20)
    height = body_h + 2 * MARGIN + block_h + 4
    top = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" '
        f'height="{height:.0f}" role="img" aria-labelledby="t d" font-family="{FONT}">',
        f'<title id="t">{escape(str(spec["title"]))}</title><desc id="d">{escape(desc)}</desc>',
        f'<defs><pattern id="g1" width="16" height="16" patternUnits="userSpaceOnUse">'
        f'<path d="M16 0H0V16" fill="none" stroke="{t["minor"]}"/></pattern>'
        f'<pattern id="g2" width="80" height="80" patternUnits="userSpaceOnUse">'
        f'<path d="M80 0H0V80" fill="none" stroke="{t["major"]}"/></pattern>'
        f'<marker id="a" viewBox="0 0 10 10" refX="9.5" refY="5" markerWidth="8" markerHeight="8" '
        f'orient="auto-start-reverse"><path d="M0 1L10 5L0 9z" fill="{t["line"]}"/></marker></defs>',
        f'<rect width="100%" height="100%" fill="{t["bg"]}"/><rect width="100%" height="100%" fill="url(#g1)"/>'
        f'<rect width="100%" height="100%" fill="url(#g2)"/>',
        f'<rect x="16" y="16" width="{width - 32:.0f}" height="{height - 32:.0f}" fill="none" '
        f'stroke="{t["line"]}" stroke-width="1.5"/>',
    ]
    bx, by = width - 16 - block_w, height - 16 - block_h
    out = [f'<rect x="{bx:.1f}" y="{by:.1f}" width="{block_w:.1f}" height="{block_h}" fill="{t["fill"]}" '
           f'stroke="{t["line"]}" stroke-width="1.5"/>']
    y = by + 23
    for line in title:
        out.append(text(bx + 14, y, line, 14, t["text"], "start", 600))
        y += 18
    for line in meta:
        out.append(text(bx + 14, y, line, 11.5, t["muted"], "start"))
        y += 16
    return top, (width - body_w) / 2, MARGIN, out


def validate_sequence(spec):
    if not str(spec.get("title", "")).strip():
        raise SpecError("spec needs a title")
    actors, messages = spec.get("actors") or [], spec.get("messages") or []
    ids = [a.get("id") for a in actors]
    if not 2 <= len(actors) <= MAX_ACTORS:
        raise SpecError(f"a sequence needs 2 to {MAX_ACTORS} actors")
    if None in ids or len(set(ids)) != len(ids):
        raise SpecError("every actor needs its own id")
    if not all(str(a.get("label", "")).strip() for a in actors):
        raise SpecError("every actor needs a label")
    if not 1 <= len(messages) <= MAX_MESSAGES:
        raise SpecError(f"a sequence needs 1 to {MAX_MESSAGES} messages")
    for m in messages:
        ends = m.get("over") if "note" in m else [m.get("from"), m.get("to")]
        if not ends or not isinstance(ends, list) or any(e not in ids for e in ends):
            raise SpecError(f"message {m}: unknown actor")
        if not str(m.get("note") or m.get("label") or "").strip():
            raise SpecError(f"message {m}: no text")
        if "note" not in m and ends[0] == ends[1]:
            raise SpecError(f"message {m}: for something one actor does, use a note over it")
    return actors, messages


def render_sequence(spec, t):
    actors, messages = validate_sequence(spec)
    lane = {a["id"]: LANE_W * (n + 0.5) for n, a in enumerate(actors)}
    boxes = [(wrap(a["label"], 13), wrap(a.get("note", ""), 15)) for a in actors]
    head = max(20 + 16 * len(lab) + 14 * len(note) for lab, note in boxes)
    body, y = [], head + 14
    for m in messages:
        xs = [lane[i] for i in (m["over"] if "note" in m else (m["from"], m["to"]))]
        left, right = min(xs), max(xs)
        if "note" in m:
            left, right = left - LANE_W / 2 + 6, right + LANE_W / 2 - 6
            lines = wrap(m["note"], int((right - left - 12) / (EDGE_SIZE * 0.61)))
            h = 15 * len(lines) + 10
            body.append(("note", left, y, right - left, h, lines))
            y += h + 14
        else:
            lines = wrap(m["label"], int((right - left - 10) / (EDGE_SIZE * 0.61)))
            y += 15 * len(lines) + 4
            body.append(("line", xs[0], y, xs[1], m.get("dashed"), lines))
            y += 18
    desc = "; ".join(m.get("note") or f'{m["from"]} -> {m["to"]} ({m["label"]})' for m in messages)
    top, dx, dy, bottom = sheet(spec, t, LANE_W * len(actors), y, desc)
    out = []
    for a, (lab, note) in zip(actors, boxes):
        x = lane[a["id"]] + dx
        out.append(f'<path d="M{x:.1f} {dy + head:.1f}V{dy + y:.1f}" stroke="{t["muted"]}" stroke-dasharray="3 5"/>')
        out.append(f'<rect x="{x - LANE_W / 2 + 6:.1f}" y="{dy:.1f}" width="{LANE_W - 12}" height="{head}" '
                   f'fill="{t["fill"]}" stroke="{t["line"]}" stroke-width="1.5"/>')
        base = dy + (head - 16 * len(lab) - 14 * len(note)) / 2 + 12
        out += [text(x, base + 16 * i, line, 13, t["text"], weight=600) for i, line in enumerate(lab)]
        base += 16 * len(lab)
        out += [text(x, base + 14 * i, line, EDGE_SIZE, t["muted"]) for i, line in enumerate(note)]
    for kind, x, my, a, b, lines in body:
        my += dy
        if kind == "note":
            out.append(f'<rect x="{x + dx:.1f}" y="{my:.1f}" width="{a:.1f}" height="{b}" fill="{t["fill"]}" '
                       f'stroke="{t["accent"]}" stroke-width="1.5"/>')
            out += [text(x + dx + a / 2, my + 17 + 15 * i, line, EDGE_SIZE, t["text"]) for i, line in enumerate(lines)]
            continue
        dash = ' stroke-dasharray="5 4"' if b else ""
        out.append(f'<path d="M{x + dx:.1f} {my:.1f}H{a + dx:.1f}" fill="none" stroke="{t["line"]}" '
                   f'stroke-width="1.5"{dash} marker-end="url(#a)"/>')
        mid, w = (x + a) / 2 + dx, max(text_w(line, EDGE_SIZE) for line in lines) + 6
        up = my - 15 * len(lines) - 4
        out.append(f'<rect x="{mid - w / 2:.1f}" y="{up:.1f}" width="{w:.1f}" height="{15 * len(lines)}" '
                   f'fill="{t["bg"]}"/>')
        out += [text(mid, up + 12 + 15 * i, line, EDGE_SIZE, t["text"]) for i, line in enumerate(lines)]
    return "\n".join(top + out + bottom + ["</svg>"]) + "\n"


def render(spec, theme="blueprint"):
    t = THEMES[theme]
    if isinstance(spec, dict) and spec.get("type", "flow") not in ("flow", "sequence"):
        raise SpecError("type must be flow or sequence")
    if isinstance(spec, dict) and spec.get("type") == "sequence":
        return render_sequence(spec, t)
    nodes, edges = validate(spec)
    direction = spec.get("direction", "auto")
    if direction == "auto":
        depth = max(rank_nodes([n["id"] for n in nodes], edges)[0].values()) + 1
        right = depth <= 3 or (depth == 4 and not any(e.get("label") for e in edges))
    else:
        right = direction == "right"
    layers, chains, back = layout(nodes, edges, right)
    paths = route(layers, chains)

    def swap(c, m):
        return (m, c) if right else (c, m)

    every = [x for layer in layers for x in layer]
    corners = [swap(x.c + s * x.cross / 2, x.m + s * x.main / 2) for x in every for s in (-1, 1)]
    corners += [swap(*p) for path in paths for p in path]
    x0, y0 = min(p[0] for p in corners), min(p[1] for p in corners)
    body_w, body_h = max(p[0] for p in corners) - x0, max(p[1] for p in corners) - y0

    def at(c, m):
        x, y = swap(c, m)
        return x + dx, y + dy

    desc = "; ".join(f'{e["from"]} -> {e["to"]}' + (f' ({e["label"]})' if e.get("label") else "") for e in edges)
    top, dx, dy, bottom = sheet(spec, t, body_w, body_h, desc)
    dx, dy = dx - x0, dy - y0
    out = []
    for k, path in enumerate(paths):
        pts = [at(*p) for p in path]
        if k in back:
            pts.reverse()
        dash = ' stroke-dasharray="5 4"' if edges[k].get("dashed") else ""
        out.append(f'<path d="{path_d(pts)}" fill="none" stroke="{t["line"]}" stroke-width="1.5"{dash} '
                   f'marker-end="url(#a)"/>')
    for it in every:
        x, y = at(it.c, it.m)
        if it.node:
            out += draw_node(it, x, y, t)
        elif it.label:
            out.append(f'<rect x="{x - it.w / 2:.1f}" y="{y - it.h / 2:.1f}" width="{it.w:.1f}" '
                       f'height="{it.h}" fill="{t["bg"]}"/>')
            for i, line in enumerate(it.label):
                out.append(text(x, y - it.h / 2 + 14 + 15 * i, line, EDGE_SIZE, t["muted"]))
    return "\n".join(top + out + bottom + ["</svg>"]) + "\n"


def main():
    ap = argparse.ArgumentParser(description="Draw a flow or sequence diagram as SVG.")
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--theme", choices=THEMES, default="blueprint")
    a = ap.parse_args()
    try:
        with open(a.spec, encoding="utf-8") as f:
            svg = render(json.load(f), a.theme)
    except (SpecError, json.JSONDecodeError) as e:
        sys.exit(f"diagram.py: {e}")
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(a.out)


if __name__ == "__main__":
    main()
