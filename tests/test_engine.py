"""Exercise the public CLI, including validation and the offline HTML data boundary."""

import json
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills" / "skill-to-graph" / "scripts" / "skill_to_graph.py"
DEMO = ROOT / "examples" / "release-notes"
OVERLAY = DEMO.with_suffix(".graph.json")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Page(HTMLParser):
    """Inspect the actual data element as parsed by an HTML reader."""

    def __init__(self, path):
        super().__init__()
        self.in_data = False
        self.parts = []
        self.tags = []
        self.scripts = []
        self.feed(path.read_text(encoding="utf-8"))
        self.close()
        self.payload = json.loads("".join(self.parts))

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        if tag == "script":
            attr = dict(attrs)
            self.scripts.append(attr)
            self.in_data = attr.get("type") == "application/json" and attr.get("id") == "data"

    def handle_data(self, data):
        if self.in_data:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_data = False


class EngineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.page = self.work / "skill-graph.html"
        self.graph = self.work / "graph.json"
        self.snap = self.work / "snapshot.json"
        self.skill = self.work / "local skill"
        self.skill.mkdir()
        self.entry = self.skill / "SKILL.md"
        self.entry.write_text("# Demo\n1. Read input.\n2. Return output.\n", encoding="utf-8")

    def cli(self, *args, error=False):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(CLI), *map(str, args)],
            cwd=self.work,
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=20,
        )
        if error:
            self.assertNotEqual(result.returncode, 0, args)
            self.assertTrue(result.stderr)
            self.assertNotIn("Traceback", result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def test_demo_overlay_and_offline_reader(self):
        out = self.work / "nested" / "带空格 report.html"
        self.cli(
            DEMO,
            "--graph",
            OVERLAY,
            "-o",
            out,
            "--json",
            self.graph,
            "--lang",
            "zh",
            "--view",
            "architecture",
        )
        self.assertFalse(self.page.exists())
        page = Page(out)
        self.assertFalse(any("src" in tag for tag in page.scripts))
        payload = page.payload
        self.assertEqual((payload["lang"], payload["view"]), ("zh", "architecture"))
        graph = read_json(self.graph)
        self.assertEqual(payload["graph"], graph)
        self.assertNotIn("files", graph)
        self.assertEqual(set(graph["views"]), {"overview", "workflow", "architecture"})
        self.assertEqual(graph["curated"], ["workflow"])
        flow = graph["views"]["workflow"]
        self.assertEqual(flow["scenarios"], read_json(OVERLAY)["views"]["workflow"]["scenarios"])
        self.assertTrue(any(n.get("parent") == "sort" for n in flow["nodes"]))
        for path, source in payload["files"].items():
            self.assertEqual(source, (DEMO / path).read_text(encoding="utf-8"))
            self.assertEqual(len(source.splitlines()), graph["lines"][path])

    def test_html_round_trips_markup_as_inert_data(self):
        value = "</title></script><stg-untrusted>雪 & @@STYLE@@</stg-untrusted>"
        raw = f"---\nname: {value}\ndescription: 处理数据。\n---\n# 操作\n1. {value}\n"
        self.entry.write_text(raw, encoding="utf-8")
        self.cli(self.entry)
        page = Page(self.page)
        self.assertNotIn("stg-untrusted", page.tags)
        self.assertNotIn("<stg-untrusted>", self.page.read_text(encoding="utf-8"))
        self.assertEqual(page.payload["graph"]["name"], value)
        self.assertEqual(page.payload["files"]["SKILL.md"], raw)
        self.assertEqual(page.payload["lang"], "zh")

    def test_no_source_omits_bodies_but_keeps_line_references(self):
        sentinel = "body-marker-239504"
        (self.skill / "helper.py").write_text(
            f"# {sentinel}\nraise SystemExit(7)\n", encoding="utf-8"
        )
        self.cli(self.skill, "--json", self.graph, "--no-source")
        payload = Page(self.page).payload
        self.assertEqual(payload["files"], {})
        self.assertEqual(payload["graph"]["lines"]["helper.py"], 2)
        for path in (self.page, self.graph):
            self.assertNotIn(sentinel, path.read_text(encoding="utf-8"))

    def test_snapshot_is_reusable_and_detects_edits(self):
        self.cli(self.skill, "--snapshot", self.snap)
        self.assertFalse(self.page.exists())
        snapshot = read_json(self.snap)
        self.entry.unlink()
        self.cli("--from-snapshot", self.snap)
        payload = Page(self.page).payload
        self.assertEqual(payload["files"], snapshot["files"])
        self.assertEqual(payload["graph"]["fingerprint"], snapshot["fingerprint"])
        self.page.unlink()
        snapshot["files"]["SKILL.md"] += "changed"
        self.snap.write_text(json.dumps(snapshot), encoding="utf-8")
        self.cli("--from-snapshot", self.snap, error=True)
        self.assertFalse(self.page.exists())

    def test_inspect_inventory_and_numbered_snapshot_excerpt(self):
        self.entry.write_text("# Demo\n原始数据\n\x1b[31mRed\nLast\n", encoding="utf-8")
        inventory = self.cli(self.skill, "--inspect").stdout
        self.cli(self.skill, "--snapshot", self.snap)
        self.assertIn(read_json(self.snap)["fingerprint"], inventory)
        self.assertRegex(inventory, r"4\s+SKILL\.md")
        self.assertNotIn("原始数据", inventory)
        selection = self.cli(
            "--from-snapshot", self.snap, "--inspect", "SKILL.md", "--range", "2:3"
        ).stdout
        self.assertNotIn("\x1b", selection)
        self.assertEqual(
            [line.split(maxsplit=1) for line in selection.splitlines()],
            [["2", "原始数据"], ["3", r"\x1b[31mRed"]],
        )
        self.assertFalse(self.page.exists())

    def test_inspect_rejects_non_sources_and_invalid_ranges(self):
        for args in (
            ("--range", "1:2"),
            ("--inspect", "../other.md"),
            ("--inspect", "--json", self.graph),
        ):
            with self.subTest(args=args):
                self.cli(self.skill, *args, error=True)
        for span in ("2", "1:2:3", "0:2", "3:1", "a:b"):
            with self.subTest(span=span):
                self.cli(self.skill, "--inspect", "SKILL.md", "--range", span, error=True)
        self.assertFalse(self.page.exists())
        self.assertFalse(self.graph.exists())

    def test_invalid_overlay_never_publishes_partial_results(self):
        for case, update in (
            ("unknown file", lambda v: v["nodes"][0]["source"].update(file="missing.md")),
            ("zero line", lambda v: v["nodes"][0]["source"].update(start=0)),
            ("line out of range", lambda v: v["nodes"][0]["source"].update(end=9999)),
            ("reversed lines", lambda v: v["nodes"][0]["source"].update(start=4, end=3)),
            ("missing parent", lambda v: v["nodes"][0].update(parent="missing")),
            ("cyclic hierarchy", lambda v: v["nodes"][1].update(parent="read")),
            ("duplicate id", lambda v: v["nodes"][1].update(id="history")),
            ("broken edge", lambda v: v["edges"][0].update(to="unknown")),
            ("disconnected scenario", lambda v: v["edges"].pop(0)),
            ("non-flow scenario", lambda v: v["edges"][0].update(kind="reference")),
            ("missing scenario path", lambda v: v["scenarios"][0].pop("path")),
            ("nested scenario path", lambda v: v["scenarios"][0].update(path=["read", "flag"])),
        ):
            with self.subTest(case=case):
                overlay = read_json(OVERLAY)
                update(overlay["views"]["workflow"])
                self.graph.write_text(json.dumps(overlay), encoding="utf-8")
                self.cli(DEMO, "--graph", self.graph, "--json", "out.json", error=True)
                self.assertFalse(self.page.exists())
                self.assertFalse((self.work / "out.json").exists())

    def test_edited_source_invalidates_exported_graph(self):
        self.cli(self.skill, "--json", self.graph)
        self.entry.write_text("# Changed\n1. Read input.\n2. Return output.\n", encoding="utf-8")
        self.page.unlink()
        self.cli(self.skill, "--graph", self.graph, error=True)
        self.assertFalse(self.page.exists())

    def test_bad_arguments_and_json(self):
        for args in (
            (),
            ("missing",),
            (self.skill, "--snapshot", self.snap, "--no-source"),
            (self.skill, "--from-snapshot", self.snap),
        ):
            with self.subTest(args=args):
                self.cli(*args, error=True)
        for raw in ("{", "null", "[]", '{"views": {}}'):
            with self.subTest(raw=raw):
                self.graph.write_text(raw, encoding="utf-8")
                self.cli(self.skill, "--graph", self.graph, error=True)
        self.assertFalse(self.page.exists())

    def test_existing_output_requires_force_and_is_checked_before_writes(self):
        self.graph.write_text("keep me", encoding="utf-8")
        self.cli(self.skill, "--json", self.graph, error=True)
        self.assertEqual(self.graph.read_text(encoding="utf-8"), "keep me")
        self.assertFalse(self.page.exists())
        self.cli(self.skill, "--json", self.graph, "--force")
        self.assertEqual(Page(self.page).payload["graph"], read_json(self.graph))

    def test_force_cannot_clobber_inputs_or_reuse_output_path(self):
        original = self.entry.read_bytes()
        self.cli(self.skill, "--force", "-o", self.entry, error=True)
        self.assertEqual(self.entry.read_bytes(), original)
        self.cli(self.skill, "--force", "-o", self.page, "--json", self.page, error=True)
        self.assertFalse(self.page.exists())
        self.cli(self.skill, "--snapshot", self.snap)
        before = self.snap.read_bytes()
        self.cli("--from-snapshot", self.snap, "--force", "-o", self.snap, error=True)
        self.assertEqual(self.snap.read_bytes(), before)

    def test_force_rejects_symbolic_link_output(self):
        destination = self.work / "prior-report.html"
        destination.write_text("keep", encoding="utf-8")
        try:
            self.page.symlink_to(destination)
        except OSError:
            self.skipTest("Cannot create symbolic links on this system")
        self.cli(self.skill, "--force", error=True)
        self.assertTrue(self.page.is_symlink())
        self.assertEqual(destination.read_text(encoding="utf-8"), "keep")
