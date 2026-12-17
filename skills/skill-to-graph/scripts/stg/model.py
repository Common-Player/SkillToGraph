"""Build and validate a portable, source-backed SkillToGraph document."""

import hashlib
import json
import re
from pathlib import PurePosixPath

VIEWS = ("workflow", "overview", "architecture")
KINDS = set("skill group step decision tool rule output input file script resource".split())
RELATIONS = {"flow", "reference", "contains", "inferred"}
ID = re.compile(r"[A-Za-z0-9_.-]{1,80}")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def string(value, context, limit=120, required=True):
    require(
        isinstance(value, str) and len(value) <= limit and (not required or value.strip()),
        f"{context} must be {'nonempty ' if required else ''}text up to {limit} characters",
    )
    return value


def validate_files(files):
    require(
        isinstance(files, dict) and "SKILL.md" in files and len(files) <= 256,
        "Expected a source map with SKILL.md and at most 256 files",
    )
    size = 0
    for path, content in files.items():
        p = PurePosixPath(path)
        require(
            p.parts and not p.is_absolute() and ".." not in p.parts and "\\" not in path,
            f"Invalid relative source path {path!r}",
        )
        require(isinstance(content, str), f"Expected text in {path!r}")
        size += len(content.encode("utf-8"))
    require(size <= 4 * 1024**2, "Source set exceeds 4 MiB")
    require(files["SKILL.md"].strip(), "SKILL.md is empty")


def fingerprint(files):
    encoded = json.dumps(files, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _check_view(name, view, lengths):
    require(isinstance(view, dict), f"Invalid {name} view")
    nodes = view.get("nodes")
    edges = view.get("edges")
    require(isinstance(nodes, list) and 1 <= len(nodes) <= 600, f"{name}: expected 1–600 nodes")
    require(isinstance(edges, list) and len(edges) <= 2000, f"{name}: expected at most 2000 edges")
    index = {}
    clean_nodes = []
    for i, node in enumerate(nodes):
        label = f"{name}.nodes[{i}]"
        require(isinstance(node, dict), f"Expected an object at {label}")
        key = node.get("id")
        require(
            isinstance(key, str) and ID.fullmatch(key) and key not in index,
            f"{label}: invalid or duplicate id {key!r}",
        )
        label = f"{name}.{key}"
        kind = node.get("kind")
        require(isinstance(kind, str) and kind in KINDS, f"{label}: unsupported kind {kind!r}")
        src = node.get("source")
        require(isinstance(src, dict), f"{label} needs a source object")
        file, start, end = (src.get(k) for k in ("file", "start", "end"))
        require(isinstance(file, str) and file in lengths, f"{label}: unknown file {file!r}")
        require(
            type(start) is int and type(end) is int and 1 <= start <= end <= lengths[file],
            f"{label}: lines {start}–{end} outside {file} (1–{lengths[file]})",
        )
        out = {
            "id": key,
            "label": string(node.get("label"), label + ".label"),
            "kind": kind,
            "description": string(node.get("description", ""), label + ".description", 1200, False),
            "source": {"file": file, "start": start, "end": end},
        }
        if node.get("parent") is not None:
            out["parent"] = string(node["parent"], label + ".parent", 80)
        index[key] = out
        clean_nodes.append(out)

    for node in clean_nodes:
        cursor = node
        seen = set()
        while "parent" in cursor:
            parent = cursor["parent"]
            require(parent in index, f"{name}: missing parent {parent}")
            require(
                parent not in seen and len(seen) < 6, f"{name}: cyclic or too deep group {parent}"
            )
            seen.add(parent)
            cursor = index[parent]

    clean_edges, pairs = [], set()
    for i, edge in enumerate(edges):
        ctx = f"{name}.edges[{i}]"
        require(isinstance(edge, dict), f"Invalid {ctx}")
        a, b = (string(edge.get(k), ctx + "." + k, 80) for k in ("from", "to"))
        require(a in index and b in index, f"{ctx} points to a missing node")
        kind = edge.get("kind", "flow")
        require(isinstance(kind, str) and kind in RELATIONS, f"{ctx}: unsupported edge kind")
        clean_edges.append(
            {
                "from": a,
                "to": b,
                "kind": kind,
                "label": string(edge.get("label", ""), ctx + ".label", 200, False),
            }
        )
        if kind in ("flow", "inferred"):
            pairs.add((a, b))

    scenarios = view.get("scenarios", [])
    require(isinstance(scenarios, list) and len(scenarios) <= 40, f"Invalid {name} scenarios")
    clean_scenarios = []
    for scenario in scenarios:
        require(isinstance(scenario, dict), "Expected a scenario object")
        title = string(scenario.get("label"), "scenario.label")
        path = scenario.get("path")
        require(
            isinstance(path, list)
            and 2 <= len(path) <= 600
            and all(isinstance(p, str) and p in index and "parent" not in index[p] for p in path)
            and all(pair in pairs for pair in zip(path, path[1:])),
            f"{title}: expected a path of connected top-level flow nodes",
        )
        clean_scenarios.append({"label": title, "path": path})
    return {"nodes": clean_nodes, "edges": clean_edges, "scenarios": clean_scenarios}


def build(files, meta, overlay=None):
    from .analyze import analyze

    validate_files(files)
    require(isinstance(meta, dict), "Invalid source metadata")
    digest = fingerprint(files)
    result = analyze(files)
    custom = {}
    if overlay is not None:
        require(
            isinstance(overlay, dict) and isinstance(overlay.get("views"), dict),
            "The graph needs a views object",
        )
        require(
            overlay.get("fingerprint", digest) == digest,
            "This graph references different sources. Regenerate it for this snapshot.",
        )
        custom = overlay["views"]
        require(
            custom and set(custom).issubset(VIEWS), "Expected workflow, overview or architecture"
        )
    lengths = {
        p: max(1, len(t.splitlines()), t.count("\n") + int(not t.endswith("\n")))
        for p, t in files.items()
    }
    views = {
        name: _check_view(name, custom.get(name, result["views"][name]), lengths) for name in VIEWS
    }
    warnings = [str(w) for x in (meta, result) for w in x.get("warnings", [])][:100]
    source = {"origin": str(meta.get("origin", "SKILL.md")), "warnings": warnings}
    if isinstance(meta.get("url"), str) and re.fullmatch(
        r"https://github\.com/[\w.%\-~/]+/", meta["url"]
    ):
        source["url"] = meta["url"]
    return {
        "version": 1,
        "name": str(result.get("name") or "Untitled skill")[:180],
        "description": str(result.get("description") or "")[:1600],
        "meta": source,
        "fingerprint": digest,
        "lines": lengths,
        "curated": list(custom),
        "views": views,
    }
