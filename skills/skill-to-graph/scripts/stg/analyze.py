"""Conservative, offline fallback graphs for skills without a semantic overlay."""

from __future__ import annotations

import re
import unicodedata

from .analyze_files import architecture
from .analyze_markdown import Part, parse

_WORKFLOW = re.compile(
    r"\b(?:workflows?|procedures?|execution flow)\b|"
    r"^(?:(?:main|agent|operating|execution|usage)\s+)?(?:steps|process|instructions)\b|"
    r"工作流|执行流程|操作流程|操作步骤|执行步骤|使用步骤|处理流程|流程$",
    re.I,
)
_RULES = re.compile(
    r"\b(?:rules?|constraints?|guidelines?|requirements?|checklists?|principles?)\b|"
    r"约束|规则|规范|清单|注意|限制",
    re.I,
)
_INDEPENDENT = re.compile(
    _RULES.pattern
    + r"|\b(?:reference|examples?|options?|capabilities|tools?|commands?|prerequisites?)\b|"
    r"前提|参考|示例|场景|能力|速查",
    re.I,
)
_CHOICE = re.compile(r"\b(?:choose|select|route|decide|branch)\b|选择|分流|路由|判断|决策", re.I)
_ALTERNATIVE = re.compile(r"^(.{1,60}?)(?:\s+[—–-]\s+|[:：]\s*|→\s*)(.+)$")
_IF = re.compile(
    r"^((?:if\s+|unless\s+|when\s+|如果|若|当).{1,120}?)(?:[,，：:]|\s+then\s+|则|→)\s*(.+)$", re.I
)
_ELSE = re.compile(r"^(?:else\b|otherwise\b|否则)[\s,，：:→]*(.+)", re.I)
_INLINE_ELSE = re.compile(r"[.;,，。；]\s*(?:else\b|otherwise\b|否则)[\s,，：:→]*", re.I)
_STOP = re.compile(r"\b(?:stop|abort|halt)\b|终止|停止", re.I)
_CHINESE = re.compile(r"[\u4e00-\u9fff]")
_KINDS = {
    "decision": r"^(?:if |unless |when |otherwise|若|如果|是否)|\?|？|识别资源|二次确认",
    "rule": r"\b(?:must|never|always|do not|avoid|forbidden)\b|必须|禁止|不得|切勿|严禁",
    "output": r"^(?:return|output|deliver|export|report|respond|write|present|send)\b|输出|返回|展示结果|导出",
    "input": r"^(?:start|input|read|collect|obtain|gather|receive|parse)\b|输入|获取|解析意图|收集|读取",
    "tool": r"\b(?:run|call|invoke|execute|use)\b|scripts/|bin/|调用|运行|执行命令",
}


def _clip(text: str, width=48) -> str:
    for index, character in enumerate(text):
        width -= 2 if unicodedata.east_asian_width(character) in "WF" else 1
        if width < 0:
            return text[:index].rstrip() + "…"
    return text


def _label(text):
    text = re.sub(
        r"^(?:workflow|工作流|方式|场景)\s*[\d一二三四五六七八九十]+[:：]\s*", "", text, flags=re.I
    )
    lead = re.split(r"(?::(?![/\\])|：|\s+[—–-]\s+|[。；]|\.\s)", text, maxsplit=1)[0]
    return _clip(lead if len(lead) > 1 else text).rstrip(".")


def _kind(text, rules=False):
    if rules or _RULES.search(text):
        return "rule"
    if _CHOICE.search(text):
        return "decision"
    for kind, pattern in _KINDS.items():
        if re.search(pattern, text, re.I):
            return kind
    return "step"


class _View:
    def __init__(self):
        self.nodes = []
        self.edges = []
        self.scenarios = []
        self.truncated = False

    def add(self, label, kind, description, path, start, end, parent=""):
        if len(self.nodes) == 600:
            self.truncated = True
            return ""
        key = f"n{len(self.nodes) + 1}"
        node = {
            "id": key,
            "kind": kind,
            "label": _clip(label.strip()) or "…",
            "description": description[:1200],
            "source": {"file": path, "start": start, "end": end},
        }
        if parent:
            node["parent"] = parent
        self.nodes.append(node)
        return key

    def link(self, a, b, kind="flow", label=""):
        if len(self.edges) == 2000:
            self.truncated = True
        elif a and b:
            self.edges.append({"from": a, "to": b, "kind": kind, "label": _clip(label, 36)})

    def data(self):
        return {"nodes": self.nodes, "edges": self.edges, "scenarios": self.scenarios}


def _content(part):
    """Prefer document structure to explanatory paragraphs."""
    entries = [p for p in part.children if p.role != "prose"]
    if any(p.role != "annotated" for p in entries):
        entries = [p for p in entries if p.role != "annotated"]
    if any(p.role == "heading" for p in entries):
        return [p for p in entries if p.role == "heading" or p.number]
    return entries or part.children


def _workflows(part):
    found = []
    for sub in part.children:
        if sub.role != "heading":
            continue
        if _WORKFLOW.search(sub.text) and not _INDEPENDENT.search(sub.text) and sub.children:
            found.append(sub)
        else:
            found.extend(_workflows(sub))
    return found


def _next(left, right):
    """Only join neighboring steps with actual numbering in the same sequence."""
    if not left or not right:
        return False
    if left == right == "1":  # Markdown's repeated 1. syntax
        return True
    digits = "一二三四五六七八九十"
    if left in digits:
        return digits.find(right) == digits.find(left) + 1
    if not all(
        piece.isdecimal() and len(piece) < 10 for n in (left, right) for piece in n.split(".")
    ):
        return False
    a, b = ([int(piece) for piece in n.split(".")] for n in (left, right))
    if len(b) > len(a):
        return b[:-1] == a and b[-1] == 1
    return a[: len(b)] == b[:-1] + [b[-1] - 1]


def _branches(part, following):
    """Recognize explicit alternatives without making up missing conditions."""
    condition = _IF.match(part.text)
    if condition:
        inline = _INLINE_ELSE.split(condition[2], maxsplit=1)
        alternative = _ELSE.match(following.text) if following else None
        positive, negative = ("是", "否") if _CHINESE.search(condition[1]) else ("Yes", "No")
        if len(inline) == 2 and all(inline):
            return (
                _clip(condition[1]),
                [(positive, inline[0], part), (negative, inline[1], part)],
                False,
            )
        if alternative:
            choices = [(positive, condition[2], part), (negative, alternative[1], following)]
            return _clip(condition[1]), choices, True

    bullets = [p for p in part.children if p.role == "bullet"]
    if len(bullets) == 2:
        condition = _IF.match(bullets[0].text)
        alternative = _ELSE.match(bullets[1].text)
        if condition and alternative:
            other = "否则" if _CHINESE.search(condition[1]) else "Otherwise"
            choices = [
                (condition[1], condition[2], bullets[0]),
                (other, alternative[1], bullets[1]),
            ]
            return _label(part.text), choices, False
    if _CHOICE.search(part.text) and 2 <= len(bullets) <= 6:
        options = [_ALTERNATIVE.match(p.text) for p in bullets]
        if all(options):
            choices = [(m[1], m[2], p) for m, p in zip(options, bullets)]
            return _label(part.text), choices, False
    return "", [], False


def _batches(view, entries, ordered):
    if len(entries) > 500:
        entries = entries[:500]
        view.truncated = True
    if len(entries) <= 12:
        return entries
    size = max(6, (len(entries) + 11) // 12)
    batches = []
    for i in range(0, len(entries), size):
        chunk = entries[i : i + size]
        label = f"{i + 1}–{i + len(chunk)} · {_label(chunk[0].text)}"
        number = str(len(batches) + 1) if ordered else ""
        batches.append(Part(label, chunk[0].start, chunk[-1].end, "batch", number, chunk))
    return batches


def _draw(view, entries, *, parent="", depth=0, rules=False, independent=False, root=""):
    """Overview uses containment, workflow uses explicit order or alternatives."""
    ordered = not independent and all(
        _next(a.number, b.number) for a, b in zip(entries, entries[1:])
    )
    entries = _batches(view, entries, ordered)
    last_number, tails = "", []
    i = 0
    while i < len(entries):
        if len(view.nodes) >= 600:
            view.truncated = True
            return
        part = entries[i]
        i += 1
        label = _label(part.text)
        children = _content(part)
        if children and all(c.role == "prose" for c in children):
            children = []
        choice, options, consume = ("", [], False)
        if not root and not rules and part.role != "batch":
            choice, options, consume = _branches(part, entries[i] if i < len(entries) else None)
        end = entries[i].end if consume else part.end
        kind = _kind(label, rules)
        if part.role == "row" and kind == "step":
            kind = "tool"
        if options:
            kind, label = "decision", choice
        elif children and (root or part.role == "batch" or not part.number):
            kind = "group"
        summary = part.text
        if part.role == "heading" and part.children and part.children[0].role == "prose":
            summary = part.children[0].text
        key = view.add(label, kind, summary, "SKILL.md", part.start, end, parent)
        if root:
            if not parent:
                view.link(root, key, "contains")
        elif not independent and _next(last_number, part.number):
            for previous in tails:
                view.link(previous, key)
        last_number = part.number
        tails = [key]
        if options:
            tails = []
            for condition, action, source in options:
                target = view.add(
                    _label(action),
                    _kind(action),
                    action,
                    "SKILL.md",
                    source.start,
                    source.end,
                    parent,
                )
                view.link(key, target, label=condition)
                if not _STOP.search(action):
                    tails.append(target)
            if consume:
                last_number = entries[i].number or last_number
                i += 1
        elif children and depth < 6:
            child_rules = rules or bool(_RULES.search(part.text))
            no_order = child_rules or bool(_INDEPENDENT.search(part.text))
            if part.role == "batch":
                no_order = independent
            _draw(
                view,
                children,
                parent=key,
                depth=depth + 1,
                rules=child_rules,
                independent=no_order,
                root=root,
            )


def _scenarios(view):
    """Offer traces only for a single visible fork with unambiguous continuation."""
    nodes = {n["id"]: n for n in view.nodes if "parent" not in n}
    incoming, outgoing = {}, {}
    for edge in view.edges:
        a, b = edge["from"], edge["to"]
        if a in nodes and b in nodes:
            incoming.setdefault(b, []).append(a)
            outgoing.setdefault(a, []).append(edge)
    for key, options in outgoing.items():
        if len(options) < 2 or not all(opt["label"] for opt in options):
            continue
        prefix = [key]
        while len(incoming.get(prefix[0], [])) == 1:
            prefix.insert(0, incoming[prefix[0]][0])
        for opt in options:
            path = prefix + [opt["to"]]
            while len(outgoing.get(path[-1], [])) == 1:
                path.append(outgoing[path[-1]][0]["to"])
            label = opt["label"]
            if label in {"Yes", "No", "是", "否"}:
                label = nodes[opt["to"]]["label"]
            view.scenarios.append({"label": label, "path": path})
        break


def analyze(files: dict[str, str]) -> dict:
    """Extract explainable graphs from text only, without running the target."""
    lines = files["SKILL.md"].lstrip("\ufeff").splitlines()
    metadata, document = parse(lines)
    headings = [p for p in document.children if p.role == "heading"]
    title = headings[0] if len(headings) == 1 and not headings[0].number else None
    section = title if title and title.children else document
    name = metadata.get("name") or (title.text if title else "Untitled skill")
    intro = next((p.text for p in section.children if p.role == "prose"), name)
    description = metadata.get("description") or intro
    overview, workflow, files_view = _View(), _View(), _View()
    intro_end = max(1, document.children[0].start - 1) if document.children else document.end
    root = overview.add(
        name, "skill", description, "SKILL.md", 1, title.start if title else intro_end
    )
    _draw(overview, _content(section), root=root, rules=bool(_RULES.search(section.text)))

    flows = _workflows(document)
    context = flows[0] if len(flows) == 1 else section
    entries = flows if len(flows) > 1 else _content(context)
    if entries:
        _draw(
            workflow,
            entries,
            rules=bool(_RULES.search(context.text)),
            independent=bool(_INDEPENDENT.search(context.text)),
        )
        _scenarios(workflow)
    else:
        workflow.add(name, "skill", description, "SKILL.md", 1, max(1, len(lines)))
    architecture(files_view, files, description)

    views = {"workflow": workflow, "overview": overview, "architecture": files_view}
    return {
        "name": name,
        "description": description,
        "views": {name: v.data() for name, v in views.items()},
        "warnings": [
            f"{name}: graph size limit reached. Some details omitted."
            for name, view in views.items()
            if view.truncated
        ],
    }
