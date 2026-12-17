"""Regression tests for the release-notes example and its source links."""

import json
from pathlib import Path
import runpy
import unittest


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "release-notes"
group = runpy.run_path(str(EXAMPLE / "scripts/group.py"))["group"]


class ReleaseNotesTest(unittest.TestCase):
    def test_subjects(self):
        grouped = group(
            "e2f7bb1 fix: keep drafts\na4fde78 feat(cli)!: change flag\n"
            "ab189dd feat: 添加预览\nfedcba9 Update build chain\n"
        )
        self.assertEqual(set(grouped), {"Fixed", "Upgrade", "Added", "Review"})
        self.assertEqual(grouped["Added"][0]["subject"], "feat: 添加预览")

    def test_preserves_commit_bodies(self):
        body = "Use v2.\n\nBREAKING CHANGE: Remove v1."
        grouped = group(f"bc71e0a fix(api): retire v1\n{body}\n\0b52df78 perf: cache\n\0")
        self.assertEqual(grouped["Upgrade"][0]["body"], body)
        self.assertEqual(grouped["Changed"][0]["hash"], "b52df78")

    def test_missing_evidence(self):
        self.assertEqual(group(""), {})
        with self.assertRaisesRegex(ValueError, "record 2"):
            group("bc71e0a fix: clarify\nmissing hash\n")

    def test_source_locations(self):
        graph = json.loads(EXAMPLE.with_suffix(".graph.json").read_text(encoding="utf-8"))
        anchors = {
            "history": "Collect commit history",
            "sort": "Sort commits",
            "breaking": "Choose the opening",
            "upgrade": "Write an upgrade guide",
            "highlight": "Pick a highlight",
            "verify": "Verify the draft",
            "notes": "Return the release notes",
            "read": "def records",
            "flag": "def section",
            "group": "def group",
        }
        for node in graph["views"]["workflow"]["nodes"]:
            with self.subTest(node=node["id"]):
                source = node["source"]
                lines = (EXAMPLE / source["file"]).read_text(encoding="utf-8").splitlines()
                self.assertIn(anchors[node["id"]], lines[source["start"] - 1])
                self.assertLessEqual(source["end"], len(lines))
