"""Resolve static references within the supplied in-memory file set."""

import posixpath
import re
from collections import defaultdict
from urllib.parse import unquote


_SCRIPT = re.compile(
    r"\.(?:pyi?|[cm]?[tj]sx?|sh|bash|zsh|fish|rb|ps1|go|rs|lua|pl|php|bat|cmd|r|sql)$",
    re.I,
)
_PATH = re.compile(r"[\w./@%+-]+")
_PY_IMPORT = re.compile(r"^\s*(?:from\s+([\w.]+)\s+)?import\s+(.+)")
_JS_IMPORT = re.compile(r"""(?:from\s+|(?:import|require)\s*\(?\s*)['"](\.[^'"]+)['"]""")
_LINK = re.compile(r"\]\(([^)#?]+)")
_ENTRY = "SKILL.md"


def _imports(source, line):
    if source.endswith(".py"):
        match = _PY_IMPORT.match(line)
        if match:
            module = match[1] or ""
            depth = len(module) - len(module.lstrip("."))
            prefix = "../" * max(0, depth - 1) + module.lstrip(".").replace(".", "/")
            if prefix:
                yield prefix + ".py"
                yield prefix + "/__init__.py"
            for item in match[2].strip("() ").split(","):
                name = item.strip().partition(" ")[0].replace(".", "/")
                yield posixpath.join(prefix, name + ".py")
    elif source.endswith((".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs")):
        for path in _JS_IMPORT.findall(line):
            yield path
            for ext in (".js", ".ts", ".jsx", ".tsx"):
                yield path + ext
                yield path + "/index" + ext


def _references(source, text, paths, basenames):
    directory = posixpath.dirname(source)
    for raw in text.splitlines():
        line = raw[:8192]
        if source.endswith(".md"):
            for target in _LINK.findall(line):
                yield posixpath.normpath(posixpath.join(directory, unquote(target.strip("<> "))))
        for path in _imports(source, line):
            local = posixpath.normpath(posixpath.join(directory, path))
            yield local if local in paths else path
        # Strip external URLs before matching local paths in prose and examples.
        local_text = re.sub(r"https?://\S+", "", line).replace("$SKILL_DIR/", "/")
        for token in _PATH.findall(local_text):
            target = token.rstrip(".")
            if not target:
                continue
            if "/" in target:
                # $SKILL_DIR/scripts/run.py, ./scripts/run.py and scripts/run.py.
                local = posixpath.normpath(posixpath.join(directory, target))
                yield local if local in paths else posixpath.normpath(target.lstrip("/"))
            elif "." in target and target in basenames:
                local = posixpath.join(directory, target)
                if local in paths:
                    yield local
                elif len(basenames[target]) == 1:
                    yield basenames[target][0]


def architecture(view, files, description):
    """Only reference what a supplied file actually mentions, including in examples."""
    names = defaultdict(list)
    groups = defaultdict(list)
    for path in sorted(files):
        names[posixpath.basename(path)].append(path)
        if path != _ENTRY:
            groups[path.partition("/")[0] if "/" in path else "."].append(path)

    ids = {}

    def add(path, parent=""):
        count = len(files[path].splitlines())
        kind = "script" if _SCRIPT.search(path) or path.startswith("bin/") else "resource"
        title = posixpath.basename(path)
        if len(names[title]) > 1:
            title = path
        summary = f"{path} · {count} lines"
        if path == _ENTRY:
            kind, summary = "skill", description
        elif path.endswith((".md", ".txt")):
            kind = "file"
        ids[path] = view.add(title, kind, summary, path, 1, max(1, count), parent)

    def add_files(paths, parent=""):
        if len(paths) <= 12:
            for path in paths:
                add(path, parent)
            return
        step = max(6, (len(paths) + 11) // 12)
        for i in range(0, len(paths), step):
            chunk = paths[i : i + step]
            label = f"Files {i + 1}–{i + len(chunk)}"
            summary = f"{chunk[0]} … {chunk[-1]}"
            folder = view.add(label, "group", summary, chunk[0], 1, 1, parent)
            add_files(chunk, folder)

    add(_ENTRY)
    if len(groups) > 12:
        add_files(sorted(path for path in files if path != _ENTRY))
    else:
        for directory, paths in groups.items():
            parent = ""
            if len(files) > 12 and len(paths) > 1:
                parent = view.add(directory + "/", "group", f"{len(paths)} files", paths[0], 1, 1)
            add_files(paths, parent)

    for path in ids:
        seen = {path}
        for target in _references(path, files[path], ids, names):
            if target in ids and target not in seen:
                view.link(ids[path], ids[target], "reference")
                seen.add(target)
