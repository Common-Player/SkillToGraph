"""Group Git log records into candidates for release notes."""

import json
import re
import sys


def records(history: str):
    """Accept NUL-terminated commits with bodies or one hash and subject per line."""
    chunks = history.split("\0") if "\0" in history else history.splitlines()
    for number, chunk in enumerate(chunks, 1):
        if not chunk.strip():
            continue
        heading, _, body = chunk.strip().partition("\n")
        match = re.fullmatch(r"([0-9a-f]{7,64})\s+(.+)", heading, re.I)
        if not match:
            raise ValueError(f"Expected a commit hash and subject in record {number}")
        yield match[1], match[2], body.strip()


def section(subject: str, body: str) -> str:
    """Prioritize breaking markers over the ordinary commit type."""
    header = re.match(r"([\w-]+)(?:\([^)]+\))?(!)?:\s+", subject)
    if (header and header[2]) or re.search(r"^BREAKING[ -]CHANGE:", body, re.M):
        return "Upgrade"
    kind = header[1].lower() if header else ""
    return {"feat": "Added", "fix": "Fixed", "perf": "Changed"}.get(kind, "Review")


def group(history: str) -> dict:
    groups = {}
    for commit, subject, body in records(history):
        bucket = section(subject, body)
        item = {"hash": commit, "subject": subject, "body": body}
        groups.setdefault(bucket, []).append(item)
    return groups


if __name__ == "__main__":
    try:
        print(json.dumps(group(sys.stdin.read()), ensure_ascii=False, indent=2))
    except ValueError as error:
        raise SystemExit(str(error)) from error
