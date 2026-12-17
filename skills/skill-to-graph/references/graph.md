# Graph format v1

Pass a UTF-8 JSON object to `--graph`. Each supplied view replaces the corresponding automatic view. The CLI also accepts its own `--json` export. A `fingerprint` from `--inspect` is optional. If present, it must match the captured files. Keep this field when editing a previously exported graph.

## Example

Given these five lines in `SKILL.md`:

```text
Read the input file.
Is the input valid?
If valid, prepare a summary.
Otherwise, ask for corrected input and stop.
Return the summary.
```

```json
{
  "views": {
    "workflow": {
      "nodes": [
        {"id":"read","kind":"input","label":"Read file","description":"Use the supplied file.","source":{"file":"SKILL.md","start":1,"end":1}},
        {"id":"valid","kind":"decision","label":"Valid input?","source":{"file":"SKILL.md","start":2,"end":4}},
        {"id":"prepare","kind":"step","label":"Summarize","source":{"file":"SKILL.md","start":3,"end":3}},
        {"id":"stop","kind":"output","label":"Request a fix","source":{"file":"SKILL.md","start":4,"end":4}},
        {"id":"return","kind":"output","label":"Return summary","source":{"file":"SKILL.md","start":5,"end":5}}
      ],
      "edges": [
        {"from":"read","to":"valid"},
        {"from":"valid","to":"prepare","label":"Yes"},
        {"from":"valid","to":"stop","label":"No"},
        {"from":"prepare","to":"return"}
      ],
      "scenarios": [
        {"label":"Valid file","path":["read","valid","prepare","return"]},
        {"label":"Invalid file","path":["read","valid","stop"]}
      ]
    }
  }
}
```

## Fields and evidence

- `views` accepts `workflow`, `overview` and `architecture`. Each view needs arrays `nodes` and `edges`. An empty edge array is appropriate for independent checks.
- The required node fields are `id`, `kind`, `label` and `source`. Use a unique ID within the view, 1–80 ASCII letters, digits or characters from `_.-`. Use concise verb phrases, ideally 2–4 words. Labels allow 120 characters. The optional `description` allows 1,200 characters. Use it to explain why a decision matters or what a tool receives and returns.
- Node kinds are `skill`, `group`, `step`, `decision`, `tool`, `rule`, `output`, `input`, `file`, `script` and `resource`. Use `rule` for constraints, approvals or verification.
- Source fields are a relative POSIX `file` path from the inventory, and one-based, inclusive integer lines `start` and `end`. Prefer the smallest passage supporting the label. Never invent a missing dependency. Put an external call's anchor at the call site.
- An edge connects existing IDs via `from` and `to`. Optional `label` is a condition up to 200 characters. Prefer short labels. Edge `kind` defaults to `flow`. Use `contains` for capability trees, `reference` for mentions or imports, and `inferred` for an uncertain transition. Cite both ends with their nodes. Never turn Markdown section order alone into control flow.
- To expand a node, set `parent` on each of its immediate children to its ID. Keep external edges on the parent and internal edges between siblings. On expansion, children replace their parent, incoming edges attach to internal roots, and outgoing edges leave from internal leaves. Avoid grouping endpoints with distinct exits or stops. Nest at most six levels.
- Optional `scenarios` list a short label and an ordered `path` of at least two **top-level** IDs. Each hop needs an existing directed `flow` or `inferred` edge. Model both success and exception paths if clear. No live execution is implied.
- Limits per view are 600 nodes, 2,000 edges and 40 scenarios. Group aggressively before reaching them. The reader uses a compact grid for very dense layouts.
