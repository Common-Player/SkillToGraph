"""Assemble a deterministic offline reader without interpreting input as HTML."""

import html
import json
import re
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[2] / "assets"


def read(path):
    return (ASSETS / path).read_text(encoding="utf-8")


def render(graph, files, lang="auto", view="workflow"):
    if lang == "auto":
        sample = graph["description"] or graph["views"]["workflow"]["nodes"][0]["label"]
        chinese = len(re.findall(r"[\u4e00-\u9fff]", sample))
        lang = "zh" if chinese * 6 > len(sample) else "en"
    payload = json.dumps(
        {"graph": graph, "files": files, "lang": lang, "view": view},
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    license_text = "\n".join(read("vendor/" + n + ".LICENSE") for n in ("dagre", "graphlib"))
    js = "\n".join(read(script) for script in ("icons.js", "labels.js", "diagram.js", "reader.js"))
    parts = {
        "MARKER": "<!-- SkillToGraph -->",
        "TITLE": html.escape(graph["name"] + " · SkillToGraph"),
        "STYLE": read("reader.css"),
        "DATA": payload,
        "JS": "/* @dagrejs/dagre 1.1.5 & graphlib 2.2.4\n"
        + license_text
        + "*/\n"
        + read("vendor/dagre.min.js")
        + ";\n(() => {\n'use strict';\n"
        + js
        + "\n})();",
    }
    return re.sub(r"@@([A-Z]+)@@", lambda m: parts[m[1]], read("reader.html"))
