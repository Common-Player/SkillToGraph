"""Observable behavior of the offline, source-linked analyzer."""

import sys
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills" / "skill-to-graph" / "scripts")
)
from stg.model import build


def graph(markdown, **files):
    return build({"SKILL.md": markdown, **files}, {})


def labels(view):
    return [n["label"] for n in view["nodes"] if "parent" not in n]


def links(view):
    ids = {n["id"]: n["label"] for n in view["nodes"]}
    return {(ids[e["from"]], ids[e["to"]]) for e in view["edges"]}


class WorkflowTests(unittest.TestCase):
    def test_frontmatter_heading_and_fences(self):
        result = graph("""---
name: "demo"
description: >-
  Combine several
  source records.
metadata:
  name: invalid
---
# Release
## Workflow
1. **Collect inputs**: Read each file.
2. Run `scripts/join.py`.
   ```shell
   # not a heading
   3. This example is not a step.
   ```
3. Return JSON.
## Rules
- Never publish.
""")
        self.assertEqual(result["name"], "demo")
        self.assertEqual(result["description"], "Combine several source records.")
        overview = result["views"]["overview"]
        self.assertEqual(labels(overview), ["demo", "Workflow", "Rules"])
        self.assertTrue(all(e["kind"] == "contains" for e in overview["edges"]))
        workflow = result["views"]["workflow"]
        self.assertEqual(labels(workflow), ["Collect inputs", "Run scripts/join.py", "Return JSON"])
        self.assertEqual([n["kind"] for n in workflow["nodes"]], ["input", "tool", "output"])
        self.assertEqual(
            workflow["nodes"][1]["source"], {"file": "SKILL.md", "start": 12, "end": 16}
        )
        self.assertEqual(len(workflow["edges"]), 2)

    def test_branch_and_merge(self):
        result = graph("""# Build
## Step 1: Gather history
## Step 2: Choose a format
- **Text** — Use a paragraph.
- **JSON** — Run an encoder.
## Step 3: Return the result
""")
        flow = result["views"]["workflow"]
        self.assertEqual(
            links(flow),
            {
                ("Gather history", "Choose a format"),
                ("Choose a format", "Use a paragraph"),
                ("Choose a format", "Run an encoder"),
                ("Use a paragraph", "Return the result"),
                ("Run an encoder", "Return the result"),
            },
        )
        self.assertEqual([s["label"] for s in flow["scenarios"]], ["Text", "JSON"])
        self.assertEqual([len(s["path"]) for s in flow["scenarios"]], [4, 4])

    def test_bilingual_if_else(self):
        flow = graph("""## 操作步骤
1. 读取数据。
2. 如果缺少字段，停止。
3. 否则，调用脚本。
4. 返回结果。
""")["views"]["workflow"]
        self.assertEqual({s["label"] for s in flow["scenarios"]}, {"停止", "调用脚本"})
        self.assertIn(("调用脚本", "返回结果"), links(flow))
        self.assertNotIn(("停止", "返回结果"), links(flow))
        inline = graph("1. If missing, stop; otherwise, run the script.\n2. Send a report.")[
            "views"
        ]["workflow"]
        self.assertEqual(len(inline["scenarios"]), 2)
        self.assertEqual(
            links(inline),
            {
                ("If missing", "stop"),
                ("If missing", "run the script"),
                ("run the script", "Send a report"),
            },
        )

    def test_independent_checks_have_no_order(self):
        for content in (
            "# Rules\n1. Check names\n2. Check errors",
            "# 规则\n- 检查拼写\n- 检查语法",
            "## Review checklist\n- [ ] Test it\n- [ ] Check it",
        ):
            with self.subTest(content=content):
                flow = graph(content)["views"]["workflow"]
                self.assertEqual(len(flow["nodes"]), 2)
                self.assertFalse(flow["edges"])
                self.assertTrue(all(n["kind"] == "rule" for n in flow["nodes"]))

    def test_nested_list_stays_nested(self):
        view = graph("""1. Prepare the draft
   1. Load dates.
   2. Read changelog.
2. Publish the draft.
""")["views"]["workflow"]
        self.assertEqual(labels(view), ["Prepare the draft", "Publish the draft"])
        self.assertEqual(
            links(view),
            {("Prepare the draft", "Publish the draft"), ("Load dates", "Read changelog")},
        )
        self.assertEqual(view["nodes"][0]["source"]["end"], 3)

    def test_nested_alternatives_are_visible(self):
        flow = graph("""1. Check the file.
   - If the format is unknown, stop.
   - Otherwise, run the import.
2. Export the report.
""")["views"]["workflow"]
        self.assertEqual(
            labels(flow), ["Check the file", "stop", "run the import", "Export the report"]
        )
        self.assertEqual(
            links(flow),
            {
                ("Check the file", "stop"),
                ("Check the file", "run the import"),
                ("run the import", "Export the report"),
            },
        )
        self.assertEqual(len(flow["scenarios"]), 2)

    def test_annotated_fenced_workflow(self):
        flow = graph("""## 工作流
```sh
# 1. 检查登录状态
test-app login
# 2. 读取记录
test-app read
```
""")["views"]["workflow"]
        self.assertEqual(links(flow), {("检查登录状态", "读取记录")})
        self.assertEqual(flow["nodes"][0]["source"]["end"], 4)

    def test_large_outline_is_folded_and_bounded(self):
        result = graph("# Steps\n" + "".join(f"{i}. Do task {i}.\n" for i in range(1, 801)))
        self.assertTrue(result["meta"]["warnings"])
        for view in result["views"].values():
            self.assertLessEqual(len(labels(view)), 13)
            self.assertLessEqual(len(view["nodes"]), 600)

    def test_minimal_and_noisy_input(self):
        for text in (
            "---\nname: only-meta\n---",
            "```\n# placeholder\n```",
            "A single paragraph.",
            "1. " + "9" * 5000 + ". word\n2. Return.",
            "# End\n" + "| " + "-" * 4096 + " |",
        ):
            with self.subTest(text=text[:20]):
                self.assertEqual(graph(text), graph(text))


class ArchitectureTests(unittest.TestCase):
    def test_local_paths_and_imports(self):
        files = {
            "scripts/run.py": "from .helpers import group\nraise SystemExit('Do not run')",
            "scripts/helpers.py": "def group(): pass",
            "references/start here.md": "[more](../other.md)",
            "other.md": "More detail",
            "scripts/main.ts": "import {show} from './show'",
            "scripts/show.ts": "export const show = () => 0;",
            "separate.md": "Standalone resource",
        }
        result = graph(
            """Run `$SKILL_DIR/scripts/run.py` and scripts/main.ts.
Read [the guide](references/start%20here.md).
Ignore https://example.com/separate.md""",
            **files,
        )
        arch = result["views"]["architecture"]
        self.assertEqual(
            links(arch),
            {
                ("SKILL.md", "run.py"),
                ("run.py", "helpers.py"),
                ("SKILL.md", "start here.md"),
                ("start here.md", "other.md"),
                ("SKILL.md", "main.ts"),
                ("main.ts", "show.ts"),
            },
        )
        self.assertTrue(all(e["kind"] == "reference" for e in arch["edges"]))
        self.assertEqual(len(arch["nodes"]), len(files) + 1)

    def test_ambiguous_names_and_file_groups(self):
        extra = {f"data/{i}.md": "Notes" for i in range(12)}
        extra.update({"one/doc.md": "A", "two/doc.md": "B"})
        arch = graph("doc.md is ambiguous. Read one/doc.md and data/1.md.", **extra)["views"][
            "architecture"
        ]
        self.assertEqual(links(arch), {("SKILL.md", "one/doc.md"), ("SKILL.md", "1.md")})
        self.assertIn("data/", labels(arch))
        self.assertNotIn("1.md", labels(arch))

    def test_large_skill_has_a_compact_initial_architecture(self):
        extra = {f"package-{i}/run.py": "pass" for i in range(255)}
        arch = graph("Use package-1/run.py", **extra)["views"]["architecture"]
        self.assertLessEqual(len(labels(arch)), 13)
        self.assertEqual(sum(n["kind"] == "script" for n in arch["nodes"]), 255)
        self.assertEqual(links(arch), {("SKILL.md", "package-1/run.py")})


if __name__ == "__main__":
    unittest.main()
