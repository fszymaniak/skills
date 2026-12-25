"""Tests for the scripts of skills/notes/blog-notes. Run: python3 -m unittest discover -s tests"""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "skills/notes/blog-notes/scripts"
sys.path.insert(0, str(SCRIPTS))
import diagram  # noqa: E402
import page  # noqa: E402

URL = "https://www.example.com/posts/wal/"


class Notes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name) / "notes"
        self.body = pathlib.Path(tmp.name) / "body.md"
        self.body.write_text("First body")

    def run_cli(self, cmd, *args, ok=True):
        r = subprocess.run([sys.executable, SCRIPTS / "notes.py", cmd, "--dir", self.dir, *args],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode == 0, ok, r.stderr)
        return r.stdout if ok else r.stderr

    def save(self, *args, title="Żółty | [log]", url=URL, date="2026-01-02", ok=True):
        return self.run_cli("save", "--title", title, "--blog", "Example", "--url", url, "--tags", "Data Bases,#wal",
                            "--body", self.body, "--date", date, *args, ok=ok)

    def note(self):
        return self.dir / "zolty-log.md"

    def test_create(self):
        self.save("--lang", "pl")
        text = self.note().read_text()
        self.assertIn("tags: [data-bases, wal]", text)
        self.assertIn("| **Notatka utworzona** | 2026-01-02 |", text)
        self.assertIn("[Żółty \\| \\[log\\]](https://www.example.com/posts/wal/)", text)
        self.assertIn("](zolty-log.md)", (self.dir / "index.md").read_text())

    def test_update_keeps_created_and_own_notes(self):
        self.save()
        self.note().write_text(self.note().read_text() + "my thought\n")
        same = "http://example.com/posts/wal?utm_source=x#top"
        self.assertIn("already covers", self.save(url=same, ok=False))
        self.body.write_text("Second body")
        self.save("--update", url=same, date="2026-03-04")
        text = self.note().read_text()
        self.assertIn("created: 2026-01-02\nupdated: 2026-03-04", text)
        self.assertIn("my thought", text)
        self.assertNotIn("First body", text)
        self.assertEqual(text.count("own-notes"), 1)
        self.assertEqual(len(list(self.dir.glob("*.md"))), 2)

    def test_reads_frontmatter_rewritten_by_obsidian(self):
        self.save()
        text = self.note().read_text().replace("tags: [data-bases, wal]", "tags:\n  - data-bases\n  - extra")
        self.note().write_text(text.replace('blog: "Example"', "blog: Example"))
        self.assertEqual(self.run_cli("tags"), "1\tdata-bases\n1\textra\n")

    def test_pasted_text_matches_by_title_and_blog(self):
        self.save(url="")
        self.assertTrue(json.loads(self.run_cli("plan", "--title", "Żółty | [log]", "--blog", "example"))["exists"])
        self.assertFalse(json.loads(self.run_cli("plan", "--title", "Żółty | [log]", "--blog", "Other"))["exists"])

    def test_refuses_to_lose_or_break_things(self):
        self.dir.mkdir()
        index = self.dir / "index.md"
        index.write_text("mine")
        self.save(ok=False)
        self.assertEqual(index.read_text(), "mine")
        self.assertFalse(self.note().exists())
        index.unlink()
        self.body.write_text("![x](diagrams/missing.svg)")
        self.assertIn("does not exist", self.save(ok=False))
        self.save(url="javascript:alert(1)", ok=False)


    def test_page_holds_diagram_and_own_notes(self):
        (self.dir / "diagrams").mkdir(parents=True)
        (self.dir / "diagrams/d.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="700"/>')
        self.body.write_text("![Flow](diagrams/d.svg)\n\nText")
        self.save()
        out = self.dir / "notes.html"
        text = out.read_text()
        self.assertIn('alt="Flow"', text)
        self.assertIn("data:image/svg+xml;base64,", text)
        self.assertNotIn("diagrams/d.svg", text)
        self.assertNotIn("My notes", text)
        self.note().write_text(self.note().read_text() + "my thought\n")
        self.run_cli("index")
        self.assertIn("<p>my thought</p>", out.read_text())
        out.write_text("mine")
        self.run_cli("index", ok=False)
        self.assertEqual(out.read_text(), "mine")


class Page(unittest.TestCase):
    def html(self, text):
        return page.render(text, pathlib.Path("/nonexistent"))

    def test_markdown(self):
        for text, want in {
            "## A `b`": "<h3>A <code>b</code></h3>",
            "a **b** *c* snake_case_name 2 * 3 * 4": "<p>a <strong>b</strong> <em>c</em> snake_case_name 2 * 3 * 4</p>",
            "- a\n  more\n  - b\n- c": "<ul><li>a more<ul><li>b</li></ul></li><li>c</li></ul>",
            "1. a\n2. b": "<ol><li>a</li><li>b</li></ol>",
            "> **x** y": "<blockquote><p><strong>x</strong> y</p></blockquote>",
            "[a \\[b\\]](https://e.com/?a=1&b=2)": '<p><a href="https://e.com/?a=1&amp;b=2">a [b]</a></p>',
            "```js\n<a> **b**\n```": "<pre><code>&lt;a&gt; **b**</code></pre>",
        }.items():
            with self.subTest(text):
                self.assertEqual(self.html(text), want)
        table = self.html("intro\n| a | b |\n|---|---|\n| x \\| y | `z` |")
        self.assertIn("<p>intro</p>", table)
        self.assertIn("<td>x | y</td><td><code>z</code></td>", table)

    def test_article_text_cannot_become_markup(self):
        out = self.html('<script>alert(1)</script> <img src=x onerror=1> [x](javascript:alert(1)) '
                        '[y](https://e.com/"onclick="1)\n\n![p](../../etc/passwd)')
        for bad in ("<script", "<img", "javascript:alert(1)\"", 'com/"onclick'):
            self.assertNotIn(bad, out)


class Diagram(unittest.TestCase):
    def spec(self, edges, **extra):
        ids = list(dict.fromkeys(i for e in edges for i in e[:2]))
        return {"title": "T <&>", "nodes": [{"id": i, "label": f"Node {i}"} for i in ids],
                "edges": [dict(zip(("from", "to", "label"), e)) for e in edges], **extra}

    def test_renders_valid_svg_with_cycles_and_long_edges(self):
        edges = [("a", "b", "x"), ("b", "c"), ("c", "a", "back"), ("a", "c"), ("b", "a")]
        for theme in diagram.THEMES:
            for direction in ("auto", "down", "right"):
                root = ET.fromstring(diagram.render(self.spec(edges, direction=direction), theme))
                arrows = [p for p in root.iter("{http://www.w3.org/2000/svg}path") if p.get("marker-end")]
                self.assertEqual(len(arrows), len(edges))

    def test_nodes_do_not_overlap(self):
        edges = [(a, b) for a in "abc" for b in "def"] + [("d", "g"), ("a", "g")]
        nodes, links = diagram.validate(self.spec(edges))
        for right in (False, True):
            layers, _, _ = diagram.layout(nodes, links, right)
            for layer in layers:
                for p, q in zip(layer, layer[1:]):
                    self.assertGreaterEqual(q.c - p.c, (p.cross + q.cross) / 2 + diagram.SEP - 0.01)

    def test_avoids_needless_crossings(self):
        edges = [("model", "rules", "ok"), ("rules", "publish", "high"), ("rules", "review", "middle"),
                 ("rules", "reject", "low"), ("model", "review", "error")]
        nodes, links = diagram.validate(self.spec(edges))
        layers, _, _ = diagram.layout(nodes, links, False)
        for up, low in zip(layers, layers[1:]):
            place = {id(x): n for n, x in enumerate(low)}
            ends = [place[id(d)] for x in up for d in sorted(x.downs, key=lambda d: place[id(d)])]
            self.assertEqual(ends, sorted(ends))

    def test_sequence(self):
        spec = {"type": "sequence", "title": "T", "actors": [{"id": i, "label": f"Actor {i}"} for i in "abc"],
                "messages": [{"from": "a", "to": "c", "label": "x < y"}, {"from": "c", "to": "b", "label": "z", "dashed": True},
                             {"over": ["a", "b"], "note": "done"}]}
        root = ET.fromstring(diagram.render(spec))
        arrows = [p for p in root.iter("{http://www.w3.org/2000/svg}path") if p.get("marker-end")]
        self.assertEqual(len(arrows), 2)
        for message in ({"from": "a", "to": "zz", "label": "x"}, {"from": "a", "to": "a", "label": "x"},
                        {"from": "a", "to": "b"}, {"over": [], "note": "x"}):
            with self.assertRaises(diagram.SpecError):
                diagram.render({**spec, "messages": [message]})

    def test_rejects_bad_specs(self):
        good = self.spec([("a", "b")])
        for bad in ({**good, "title": ""}, {**good, "edges": [{"from": "a", "to": "zz"}]},
                    {**good, "edges": [{"from": "a", "to": "a"}]}, {**good, "edges": []}):
            with self.assertRaises(diagram.SpecError):
                diagram.render(bad)


if __name__ == "__main__":
    unittest.main()
