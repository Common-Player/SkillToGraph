# SkillToGraph

[中文说明](README.zh-CN.md) · [Interactive gallery](https://common-player.github.io/SkillToGraph/) · [Download the skill](https://github.com/Common-Player/SkillToGraph/releases/latest/download/skill-to-graph.zip)

Explore an agent skill as an interactive diagram. Pick a decision, trace the branch it controls, and jump to the instructions or code behind it. The reader is a single HTML file that works offline.

[![A decision in the release-notes skill, with both branches and the supporting Markdown shown side by side](docs/reader.png)](https://common-player.github.io/SkillToGraph/release-notes.html)

## See six popular skills in action

Each link opens a specific path through a real skill. You can move between decisions, explore other branches, and open the exact lines of the pinned GitHub revision.

| Skill | Try a path |
| --- | --- |
| [Find Skills](https://common-player.github.io/SkillToGraph/maps/find-skills.html) | [What if the search finds nothing?](https://common-player.github.io/SkillToGraph/maps/find-skills.html?path=3) |
| [Agent Browser](https://common-player.github.io/SkillToGraph/maps/agent-browser.html) | [Follow a link and check whether the old button reference still works.](https://common-player.github.io/SkillToGraph/maps/agent-browser.html?path=2) |
| [Frontend Design](https://common-player.github.io/SkillToGraph/maps/frontend-design.html) | [Keep a layout the client explicitly requested.](https://common-player.github.io/SkillToGraph/maps/frontend-design.html?path=1) |
| [Grilling](https://common-player.github.io/SkillToGraph/maps/grilling.html) | [How does a decision about sync lead to the next question?](https://common-player.github.io/SkillToGraph/maps/grilling.html?path=3) |
| [Remotion Best Practices](https://common-player.github.io/SkillToGraph/maps/remotion-best-practices.html) | [Reuse a project and request an MP4.](https://common-player.github.io/SkillToGraph/maps/remotion-best-practices.html?path=2) |
| [Vercel React Best Practices](https://common-player.github.io/SkillToGraph/maps/vercel-react-best-practices.html) | [Which requests can start together?](https://common-player.github.io/SkillToGraph/maps/vercel-react-best-practices.html?path=2) |

These independent walkthroughs cover six skills selected from the [skills.sh leaderboard](https://www.skills.sh/). Each diagram uses original annotations and links to the upstream files. Dashed lines mark inferred transitions. The walkthroughs describe possible behavior without executing the target skills.

## Try the reader

Open [the release notes demo](https://common-player.github.io/SkillToGraph/release-notes.html) in your browser. This example includes its full Markdown instructions and Python source.

1. Select **Breaking change?** to see which lines determine the opening of a release note.
2. Open **Trace path → Routine release** and step through with the arrow keys.
3. Expand **Sort commits** using **+3**. Choose **Flag breaking changes** to see the Python logic.
4. Open **View full file** and click a linked line number to return to a node.

**Overview** groups capabilities and rules. **Workflow** shows steps, branches and checks. **Architecture** shows files and their references. Search with `/`, drag to pan, scroll to zoom, and press `F` to fit. **Export** saves the current diagram as SVG or Mermaid, or all views as JSON.

## Use with an agent

Install through the [skills CLI](https://www.skills.sh/docs/cli).

```sh
npx skills add Common-Player/SkillToGraph --skill skill-to-graph
```

For manual installation, copy [`skills/skill-to-graph`](skills/skill-to-graph) as a directory into a skill location used by your agent. For a project using `.agents/skills`, run the following from this repository, setting `PROJECT` to the destination project.

```sh
mkdir -p "${PROJECT:?Set PROJECT first}/.agents/skills"
cp -R skills/skill-to-graph "$PROJECT/.agents/skills/"
```

In a session that has loaded the skill, try this request.

> Use $skill-to-graph to map ./examples/release-notes. Show me what happens when a commit introduces a breaking change. Give me the HTML.

The agent reads a fixed snapshot and authors a graph grounded in source lines. It can add named scenarios, show exception paths and explain which rules apply. The Python renderer checks the references and fills in any missing views. It makes no separate model calls.

## Use the CLI

Python 3.10+ is sufficient. No pip packages, browser server or API keys are required for rendering.

```sh
STG=skills/skill-to-graph/scripts/skill_to_graph.py

# A fast static outline from a skill directory or a SKILL.md file
python3 "$STG" examples/release-notes -o out/outline.html

# A single public skill from a GitHub repository
python3 "$STG" https://github.com/anthropics/skills/tree/main/skills/pdf -o out/pdf.html

# A source-linked workflow authored for the example
python3 "$STG" examples/release-notes --graph examples/release-notes.graph.json \
  --json out/graph.json -o out/release.html
```

The direct CLI uses Markdown structure, explicit sequences, common conditional patterns and file references. It can leave independent checks unconnected. A missing edge may mean the relationship needs interpretation. Use the agent or supply a [graph overlay](skills/skill-to-graph/references/graph.md) for implicit branches or domain-specific behavior. All scenarios are **static interpretations**. No target code runs.

| Option | Effect |
| --- | --- |
| `--lang en` or `--lang zh` | Set the interface language. Node text follows its source or overlay. |
| `--view overview`, `workflow` or `architecture` | Choose the initial view. |
| `--inspect` | List captured files and a fingerprint. Add `SKILL.md --range 1:30` to inspect lines. |
| `--snapshot PATH` | Capture the source set and stop. Use `--from-snapshot PATH` in place of the target to reuse it. |
| `--graph PATH` | Supply one or more authored views. An exported JSON graph also works with the same source set. |
| `--no-source` | Omit full file contents. Keep filenames and source ranges. |
| `--force` | Replace an existing output. Omit to prevent accidental replacement. |

## Scope and privacy

- Choose one folder with a top-level `SKILL.md`. Public GitHub repository, tree and `SKILL.md` blob URLs work. Encode slashes in a branch name as `%2F`. Use a local checkout for private repositories or archives larger than 32 MiB.
- The loader captures up to 256 UTF-8 text files, 256 KiB each and 4 MiB in total. It skips symlinks, hidden entries, vendored dependencies, binaries and common sensitive filenames. Inspect **Graph info** for capture warnings. Large graphs are grouped. Very dense views switch to a grid with connections in the inspector.
- **HTML and snapshots contain source text by default.** The loader masks some credential patterns. Review every file before sharing. With `--no-source`, labels, descriptions and JSON may still quote the original. Keep private snapshots and reports outside public repositories.
- Opening the reader requires no network requests. Fetching a GitHub target downloads its public ZIP. GitHub source links open only when clicked.

## Develop

```sh
python3 -m unittest discover -s tests
python3 tools/build.py
python3 tools/showcase.py
```

The build creates `dist/skill-to-graph.zip`, unpacks it in a temporary directory and regenerates both public examples under `docs/`. Run it after changing the reader or example sources. Keep the line references in [the self-map](examples/self.zh.graph.json) up to date.

The showcase builder reads [bilingual maps and file indexes](examples/showcase) and produces the gallery and 12 readers offline. To update a source, review its new revision and line ranges, update the pinned commit and annotations, then run `python3 tools/showcase.py --refresh` with network access. Review the resulting index diff before publishing.

For the optional browser test, install Playwright and Chromium in a development environment.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 tests/browser_smoke.py
```

The standalone reader bundles [Dagre 1.1.5](skills/skill-to-graph/assets/vendor/dagre.LICENSE) with [Graphlib 2.2.4](skills/skill-to-graph/assets/vendor/graphlib.LICENSE) for graph layout. Their notices are included in the generated HTML.
