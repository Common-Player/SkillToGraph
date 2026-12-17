"""A small, source-positioned outline for agent skill instructions.

This is deliberately not a Markdown renderer. Code examples stay in source spans
without introducing spurious sections.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Part:
    text: str
    start: int
    end: int
    role: str
    number: str = ""
    children: list[Part] = field(default_factory=list)


def plain(value: str) -> str:
    value = re.sub(r"\[([^\[\]]+)\]\([^)]*\)", r"\1", value[:2048])
    return " ".join(value.replace("**", "").replace("`", "").split())


def _frontmatter(lines: list[str]) -> tuple[dict, int]:
    """Read top-level name and description scalars without a YAML dependency."""
    if not lines or lines[0].strip() != "---":
        return {}, 0
    stop = next((i for i in range(1, len(lines)) if lines[i].rstrip() in ("---", "...")), 0)
    if not stop:
        return {}, 0
    values = {}
    for i in range(1, stop):
        pair = re.match(r"^(name|description):\s*(.*)", lines[i])
        if pair:
            first = pair[2].strip()
            parts = [] if not first or first[0] in ">|" else [first]
            for j in range(i + 1, stop):
                line = lines[j]
                if line and not line[0].isspace():
                    break
                if not line.strip().startswith("#"):
                    parts.append(line.strip())
            value = " ".join(" ".join(parts).split())
            if len(value) >= 2 and value[0] in "\"'" and value[-1] == value[0]:
                value = value[1:-1]
            values[pair[1]] = value
    return values, stop + 1


# Explicit step markers and ordered list items. A dotted version number in the
# middle of an instruction is not an instruction to execute a step.
_ORDER = re.compile(
    r"^(?:(?:step|phase|stage|步骤|阶段)\s*(\d+(?:\.\d+)*)"
    r"(?:[.、:：)）\s–—-]+|$)|第([一二三四五六七八九十\d]+)步[.:：、\s–—-]*|"
    r"(\d+(?:\.\d+)*)(?:[.)）]\s+|[：、]\s*|\.(?=[\u4e00-\u9fff])))",
    re.I,
)
_FENCE = re.compile(r"^(`{3,}|~{3,})")
_DIVIDER = re.compile(r"\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?")
_HEADING = re.compile(r"^(#{1,6})\s+(.+)")
_BULLET = re.compile(r"^[-*+]\s+(?:\[[xX ]\]\s+)?")
_SEPARATORS = re.compile(r"^(?:-{3,}|\*{3,}|_{3,})$")
_ANNOTATION = re.compile(r"^(?:#\s+|[-*]\s+\[[xX ]\]\s+|│\s*)(\d{1,3})[.)、]\s*(.+?)\s*│?$")


def _annotated_steps(scope, lines, start, stop):
    """Accept a fenced workflow's numbered comments, checklist or diagram only."""
    if not re.search(r"\bworkflows?\b|工作流|流程", scope.text, re.I):
        return
    parts = []
    for i in range(start + 1, stop):
        match = _ANNOTATION.match(lines[i - 1][:2048].strip())
        if match and int(match[1]) == len(parts) + 1:
            if parts:
                parts[-1].end = i - 1
            text = plain(match[2].split("─", 1)[0])
            parts.append(Part(text, i, stop - 1, "annotated", match[1]))
    if len(parts) > 1:
        scope.children.extend(parts)


def parse(lines: list[str]) -> tuple[dict, Part]:
    meta, offset = _frontmatter(lines)
    root = Part("SKILL.md", 1, max(1, len(lines)), "root")
    sections = [(0, root)]
    items: list[tuple[int, Part]] = []
    fence = ""
    opening_line = 0
    comment = False
    paragraph = None
    for i, original in enumerate(lines[offset:], offset + 1):
        raw = original[:4096].expandtabs(4)
        stripped = raw.strip()
        if fence:
            if items:
                items[-1][1].end = i
            if stripped.startswith(fence) and not stripped.strip(fence[0]):
                fence = ""
                if not items:
                    _annotated_steps(sections[-1][1], lines, opening_line, i)
            continue
        if comment:
            comment = "-->" not in stripped
            continue
        opening = _FENCE.match(stripped)
        if opening:
            fence = opening[1]
            opening_line = i
            paragraph = None
            continue
        if stripped.startswith("<!--"):
            comment = "-->" not in stripped
            continue
        if not stripped or _SEPARATORS.fullmatch(stripped):
            paragraph = None
            continue
        heading = _HEADING.match(stripped)
        indent = len(raw) - len(raw.lstrip())
        if heading:
            level = len(heading[1])
            while sections[-1][0] >= level:
                sections.pop()[1].end = i - 1
            items.clear()
            role, text = "heading", plain(heading[2].rstrip("# "))
        else:
            while items and indent <= items[-1][0]:
                items.pop()
            bullet = _BULLET.match(stripped)
            if bullet:
                role, text = "bullet", plain(stripped[bullet.end() :])
            elif "|" in stripped and (stripped.startswith("|") or stripped.count("|") > 1):
                # Keep actual data rows from command/routing tables, but skip
                # the column headings and Markdown separator.
                if _DIVIDER.fullmatch(stripped) or (
                    i < len(lines) and _DIVIDER.fullmatch(lines[i].strip()[:4096])
                ):
                    continue
                role, text = "row", plain(stripped.strip("|").replace("|", " — "))
            else:
                role, text = "prose", plain(stripped.lstrip("> "))
        if not text:
            continue
        order = _ORDER.match(text) if role != "row" else None
        number = ""
        if order:
            number = next(n for n in order.groups() if n)
            text = text[order.end() :].strip() or text
            if role == "prose":
                role = "ordered"
        if role == "prose" and paragraph is not None and paragraph.end == i - 1:
            paragraph.text = (paragraph.text + " " + text)[:2048]
            paragraph.end = i
            continue
        part = Part(text, i, len(lines) if heading else i, role, number)
        (items or sections)[-1][1].children.append(part)
        if heading:
            sections.append((level, part))
        elif role in ("ordered", "bullet") and len(items) < 8:
            items.append((indent, part))
        paragraph = part if role in ("prose", "bullet", "ordered") else None

    def close(part: Part):
        for child in part.children:
            close(child)
            part.end = max(part.end, child.end)
        while part.end > part.start and not lines[part.end - 1].strip():
            part.end -= 1

    close(root)
    return meta, root
