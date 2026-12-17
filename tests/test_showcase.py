"""Offline checks for the pinned bilingual gallery and published readers."""

import json
import sys
import unittest
from copy import deepcopy
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import showcase


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.lang = None
        self.hrefs = []
        self.parts = []
        self.in_payload = False
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "html":
            self.lang = attrs.get("lang", "").split("-")[0]
        elif tag == "a" and attrs.get("href"):
            self.hrefs.append(attrs["href"])
        elif tag == "script":
            self.in_payload = attrs.get("id") == "data" and attrs.get("type") == "application/json"

    def handle_data(self, text):
        if self.in_payload:
            self.parts.append(text)

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_payload = False


def structure(view):
    """Labels can change. Source ranges and the order of numbered paths must agree."""
    return (
        {n["id"]: (n["kind"], n.get("parent"), n["source"]) for n in view["nodes"]},
        sorted((e["from"], e["to"], e.get("kind", "flow")) for e in view["edges"]),
        [s["path"] for s in view.get("scenarios", [])],
    )


class ShowcaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {
            path.stem: showcase.read_json(path) for path in showcase.SOURCES.glob("*.json")
        }

    def test_pinned_indexes_match_cases(self):
        self.assertEqual(set(self.cases), set(showcase.CASES))
        self.assertEqual(set(self.cases), {p.stem for p in showcase.FACTS.glob("*.json")})
        for slug, case in self.cases.items():
            with self.subTest(slug=slug):
                self.assertEqual(case["slug"], slug)
                self.assertRegex(case["commit"], r"^[0-9a-f]{40}$")
                self.assertRegex(case["repo"], r"^[\w.-]+/[\w.-]+$")
                index = showcase.read_json(showcase.FACTS / f"{slug}.json")
                url = f"https://github.com/{case['repo']}/blob/{case['commit']}/{case['path']}/"
                self.assertEqual(index["url"], url)
                self.assertRegex(index["fingerprint"], r"^[0-9a-f]{64}$")
                self.assertNotIn("files", index)
                self.assertGreater(index["lines"]["SKILL.md"], 0)
                for name in [case["path"], *index["lines"]]:
                    self.assertFalse(PurePosixPath(name).is_absolute())
                    self.assertNotIn("..", PurePosixPath(name).parts)
                for node in index["architecture"]["nodes"]:
                    if node["kind"] == "skill":
                        self.assertFalse(node.get("description"))

    def test_translations_preserve_evidence_and_scenarios(self):
        for slug, case in self.cases.items():
            with self.subTest(slug=slug):
                en, zh = (showcase.case_graph(case, lang) for lang in ("en", "zh"))
                self.assertNotEqual(case["en"]["question"], case["zh"]["question"])
                self.assertNotEqual(en["description"], zh["description"])
                for key in ("workflow", "overview", "architecture"):
                    self.assertEqual(structure(en["views"][key]), structure(zh["views"][key]))
                workflow = en["views"]["workflow"]
                self.assertTrue(workflow["scenarios"])
                self.assertTrue(any("parent" in n for n in workflow["nodes"]))

    def test_published_maps_match_authored_graphs_without_source_bodies(self):
        maps = showcase.DOCS / "maps"
        for slug, case in self.cases.items():
            for lang, suffix in (("en", ".html"), ("zh", ".zh.html")):
                with self.subTest(slug=slug, lang=lang):
                    page = Page(maps / (slug + suffix))
                    payload = json.loads("".join(page.parts))
                    self.assertEqual(page.lang, lang)
                    self.assertEqual(payload["lang"], lang)
                    self.assertEqual(payload["files"], {})
                    graph = payload["graph"]
                    self.assertNotIn("files", graph)
                    self.assertEqual(graph, showcase.case_graph(case, lang))
                    for view in graph["views"].values():
                        for node in view["nodes"]:
                            src = node["source"]
                            self.assertTrue(
                                1 <= src["start"] <= src["end"] <= graph["lines"][src["file"]],
                                node["id"],
                            )

    def test_gallery_links_open_localized_maps(self):
        for lang, name, suffix in (("en", "index.html", ".html"), ("zh", "zh.html", ".zh.html")):
            with self.subTest(lang=lang):
                page = Page(showcase.DOCS / name)
                self.assertEqual(page.lang, lang)
                expected = {f"maps/{slug}{suffix}": case for slug, case in self.cases.items()}
                self.assertIn("zh.html" if lang == "en" else "index.html", page.hrefs)
                self.assertIn("release-notes.html", page.hrefs)
                self.assertIn("self.zh.html", page.hrefs)
                linked = set()
                for href in page.hrefs:
                    url = urlsplit(href)
                    if url.scheme or url.netloc or not url.path:
                        continue
                    path = PurePosixPath(url.path).as_posix()
                    self.assertTrue((showcase.DOCS / path).is_file(), href)
                    if not path.startswith("maps/"):
                        continue
                    self.assertIn(path, expected, href)
                    linked.add(path)
                    query = parse_qs(url.query)
                    graph = showcase.case_graph(expected[path], lang)
                    view = graph["views"][query.get("view", ["workflow"])[0]]
                    for number in query.get("path", []):
                        self.assertTrue(1 <= int(number) <= len(view["scenarios"]), href)
                self.assertEqual(linked, set(expected))

    def test_stale_source_and_disconnected_paths_are_rejected(self):
        case = next(iter(self.cases.values()))
        changed = deepcopy(case)
        changed["commit"] = "0" * 40
        with self.assertRaises(ValueError):
            showcase.case_graph(changed, "en")

        changed = deepcopy(case)
        view = changed["en"]["views"]["workflow"]
        anchor = view["nodes"][0]["source"]
        anchor["end"] = showcase.case_graph(case, "en")["lines"][anchor["file"]] + 1
        with self.assertRaises(ValueError):
            showcase.case_graph(changed, "en")

        changed = deepcopy(case)
        view = changed["zh"]["views"]["workflow"]
        a, b = view["scenarios"][0]["path"][:2]
        view["edges"] = [e for e in view["edges"] if (e["from"], e["to"]) != (a, b)]
        with self.assertRaises(ValueError):
            showcase.case_graph(changed, "zh")
