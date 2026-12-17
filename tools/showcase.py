"""Publish authored maps, source anchors and file relationships without upstream bodies.

Normal builds are offline. To review new versions, update the pins and annotations
in examples/showcase, then run with --refresh and inspect the metadata diff.
"""

import argparse
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/skill-to-graph/scripts"))
from stg.inputs import load
from stg.model import build, fingerprint, _check_view, require
from stg.render import render

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "examples/showcase"
FACTS = SOURCES / "indexes"
DOCS = ROOT / "docs"

# Approximate total installs on the individual skills.sh listings on 2026-12-17.
CASES = {
    "find-skills": ("4.8M", "search", "#087969", "#e1f6ee"),
    "agent-browser": ("2.1M", "browser", "#3c5fb5", "#e7efff"),
    "frontend-design": ("1.3M", "design", "#b45632", "#ffebe1"),
    "grilling": ("1.3M", "conversation", "#7553b5", "#f0ebff"),
    "remotion-best-practices": ("1.1M", "video", "#ac4975", "#fbe9f2"),
    "vercel-react-best-practices": ("997.7K", "code", "#126d91", "#e1f3fb"),
}
ESC = html.escape


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def index_source(case, cache):
    """Keep only names, line counts, relations and checksums for reproducible local builds."""
    slug = case["slug"]
    if cache:
        snapshot = read_json(cache / f"{slug}.json")
        files, meta = snapshot["files"], snapshot["meta"]
        require(
            snapshot["fingerprint"] == fingerprint(files),
            f"Snapshot changed for {slug}",
        )
    else:
        files, meta = load(
            f"https://github.com/{case['repo']}/tree/{case['commit']}/{case['path']}"
        )
    expected = source_url(case)
    require(meta.get("url") == expected, f"Pin mismatch for {slug}")
    graph = build(files, meta, case["en"])
    build(files, meta, case["zh"])
    arch = graph["views"]["architecture"]
    for n in arch["nodes"]:
        if n["kind"] == "skill":
            n["description"] = ""
    index = {
        "url": expected,
        "fingerprint": graph["fingerprint"],
        "lines": graph["lines"],
        "architecture": arch,
        "warnings": [w for w in graph["meta"]["warnings"] if w.startswith("Skipped ")],
    }
    FACTS.mkdir(exist_ok=True)
    (FACTS / f"{slug}.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def source_url(case):
    return f"https://github.com/{case['repo']}/blob/{case['commit']}/{case['path']}/"


def case_graph(case, lang):
    info = case[lang]
    source = read_json(FACTS / (case["slug"] + ".json"))
    require(
        source["url"] == source_url(case),
        "Recreate the source index after changing a pin",
    )
    lines = source["lines"]
    views = {
        key: _check_view(key, info["views"][key], lines)
        for key in ("workflow", "overview")
    }
    arch = _check_view("architecture", source["architecture"], lines)
    for n in arch["nodes"]:
        if n["kind"] == "skill":
            n["description"] = info["description"]
        elif lang == "zh":
            n["label"] = re.sub(r"^Files (\d+)", r"文件 \1", n["label"])
            n["description"] = (
                n["description"].replace(" lines", " 行").replace(" files", " 个文件")
            )
    views["architecture"] = arch
    return {
        "version": 1,
        "name": case["slug"],
        "description": info["description"],
        "meta": {
            "origin": case["repo"] + "/" + case["path"],
            "url": source["url"],
            "warnings": source["warnings"],
        },
        "fingerprint": source["fingerprint"],
        "lines": lines,
        "curated": ["workflow", "overview"],
        "views": views,
    }


def map_name(slug, lang):
    return slug + (".zh" if lang == "zh" else "") + ".html"


def reader(case, lang):
    graph = case_graph(case, lang)
    page = render(graph, {}, lang=lang)
    zh = lang == "zh"
    home = "../zh.html" if zh else "../index.html"
    alternate = map_name(case["slug"], "en" if zh else "zh")
    # This small layer belongs only to the gallery. Standalone reports do not depend on it.
    navigation = """
<script>
const brand=document.querySelector(".brand");
const home=document.createElement("a");
home.href="HOME#examples";
home.style.cssText="color:inherit;text-decoration:none";
home.title="BACK";
brand.before(home);
home.append(brand);
document.getElementById("lang").addEventListener("click", event=>{
  event.stopPropagation();
  location.href="ALT"+location.search;
});
const params=new URLSearchParams(location.search);
const tab=params.get("view");
if(["workflow","overview","architecture"].includes(tab)){
   document.querySelector('nav button[data-key="'+tab+'"]').click();
}
const route=params.get("path");
if(route && /^\\d+$/.test(route)){
  document.querySelector('#pathbar [data-action="path"]')?.click();
  const option=document.querySelector('#menu [data-key="'+(Number(route)-1)+'"]');
  if(option)option.click();
  else document.getElementById("menu").hidden=true;
}
</script>"""
    navigation = (
        navigation.replace("HOME", home)
        .replace("BACK", "返回图集" if zh else "Back to gallery")
        .replace("ALT", alternate)
    )
    page = page.replace(
        '<html lang="en">', '<html lang="zh-CN">' if zh else '<html lang="en">', 1
    )
    return page.replace("</body>", navigation + "\n</body>")


def card(case, lang):
    zh = lang == "zh"
    slug = case["slug"]
    count, icon, ink, wash = CASES[slug]
    info = case[lang]
    name = case["en"]["title"]
    listing = "https://www.skills.sh/" + case["repo"] + "/" + slug
    caption = "在 skills.sh 上查看安装量" if zh else "View installs on skills.sh"
    href = "maps/" + map_name(slug, lang)
    return f'''<article style="--tone:{ink};--tint:{wash}">
    <div class="details"><span class="glyph"><svg><use href="#{icon}"/></svg></span>
    <a class="installs" href="{listing}" aria-label="{ESC(name)} · {caption}" title="{caption}" target="_blank" rel="noreferrer"><svg><use href="#download"/></svg>{count}</a></div>
    <div class="owner">{ESC(case["repo"])}</div>
    <h3><a href="{href}">{ESC(name)}</a></h3>
    <p>{ESC(info["question"])}</p>
    <div class="foot"><span>{"查看图谱" if zh else "Explore graph"}</span><svg><use href="#arrow"/></svg></div>
    </article>'''


def gallery(cases, lang):
    zh = lang == "zh"
    template = (ROOT / "tools/gallery.html").read_text(encoding="utf-8")

    def literal(m):
        return m[2] if zh else m[1]

    page = re.sub(r"\[\[([^\n]+?)\|([^\n]+?)\]\]", literal, template)
    page = page.replace("@@CARDS@@", "\n".join(card(c, lang) for c in cases))
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--refresh",
        action="store_true",
        help="re-capture the six pinned public sources",
    )
    group.add_argument(
        "--snapshots",
        type=Path,
        help="rebuild indexes from a private snapshot directory",
    )
    args = parser.parse_args()
    cases = []
    (DOCS / "maps").mkdir(exist_ok=True)
    for slug in CASES:
        case = read_json(SOURCES / f"{slug}.json")
        require(
            case["slug"] == slug and re.fullmatch(r"[a-f0-9]{40}", case["commit"]),
            "Invalid case pin",
        )
        require(
            re.fullmatch(r"[\w.-]+/[\w.-]+", case["repo"])
            and re.fullmatch(r"[\w./-]+", case["path"]),
            "Invalid case path",
        )
        if args.refresh or args.snapshots:
            index_source(case, args.snapshots)
        for lang in ("en", "zh"):
            page = reader(case, lang)
            (DOCS / "maps" / map_name(slug, lang)).write_text(page, encoding="utf-8")
        cases.append(case)
    for lang, name in (("en", "index.html"), ("zh", "zh.html")):
        (DOCS / name).write_text(gallery(cases, lang), encoding="utf-8")
    print(f"Built {len(cases)} bilingual maps in {DOCS}")


if __name__ == "__main__":
    main()
