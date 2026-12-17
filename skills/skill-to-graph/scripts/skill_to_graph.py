#!/usr/bin/env python3
"""Turn one agent skill into a standalone, source-linked HTML diagram."""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from stg.inputs import load
from stg.model import VIEWS, build, fingerprint, require, validate_files
from stg.render import render


def arguments(argv):
    p = argparse.ArgumentParser(description=__doc__)
    choice = p.add_mutually_exclusive_group(required=True)
    choice.add_argument("target", nargs="?", help="skill directory, SKILL.md or public GitHub URL")
    choice.add_argument(
        "--from-snapshot", type=Path, metavar="FILE", help="reuse a fixed source set"
    )
    p.add_argument(
        "--inspect",
        nargs="?",
        const="",
        metavar="FILE",
        help="print a file inventory, or numbered lines of one relative source",
    )
    p.add_argument(
        "--range", dest="span", metavar="N:M", help="restrict --inspect FILE to lines N through M"
    )
    p.add_argument("--snapshot", type=Path, help="save sources as JSON and stop")
    p.add_argument("--graph", type=Path, help="JSON with one or more authored views")
    p.add_argument("-o", "--out", type=Path, help="HTML output (default: skill-graph.html)")
    p.add_argument("--json", type=Path, help="also save the graph without source bodies")
    p.add_argument("--no-source", action="store_true", help="omit the embedded source files")
    p.add_argument("--view", choices=VIEWS, default="workflow")
    p.add_argument("--lang", choices=["auto", "en", "zh"], default="auto", help="reader interface")
    p.add_argument("--force", action="store_true", help="replace existing output files")
    args = p.parse_args(argv)
    if args.snapshot and (
        args.graph or args.out or args.json or args.from_snapshot or args.no_source
    ):
        p.error("--snapshot is a separate capture step. Supply only a target and snapshot path.")
    if args.inspect is not None and (
        args.snapshot or args.graph or args.out or args.json or args.no_source
    ):
        p.error("--inspect only reads the input. Do not specify output options.")
    if args.span and not args.inspect:
        p.error("--range requires --inspect FILE")
    return args


def read_json(path):
    with path.open("rb") as f:
        data = f.read(28 * 1024**2 + 1)
    require(len(data) <= 28 * 1024**2, f"{path.name} exceeds 28 MiB")
    try:
        obj = json.loads(data)
        require(isinstance(obj, dict), f"{path}: expected a JSON object")
        return obj
    except json.JSONDecodeError as e:
        raise ValueError(f"{path}: {e}") from e


def save(outputs, force, protected):
    paths = [Path(os.path.abspath(out.expanduser())) for out, _ in outputs]
    used = {p.expanduser().resolve() for p in protected if p}
    for path in paths:
        require(
            path.resolve() not in used, f"Refusing to overwrite another input or output: {path}"
        )
        used.add(path.resolve())
        require(not path.is_symlink(), f"Refusing to replace a symlink: {path}")
        require(
            not path.exists() or (force and path.is_file()),
            f"{path} exists. Choose another name or use --force.",
        )
    for dest, (_, text) in zip(paths, outputs):
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", dir=dest.parent, encoding="utf-8", delete=False) as f:
            temp = Path(f.name)
            try:
                f.write(text)
                f.close()
                if force:
                    os.replace(temp, dest)
                else:
                    os.link(temp, dest)
            finally:
                temp.unlink(missing_ok=True)
        print(dest)


def run(args):
    protected = [args.from_snapshot, args.graph]
    if args.from_snapshot:
        snap = read_json(args.from_snapshot)
        require(isinstance(snap, dict), "Invalid snapshot")
        files, meta = snap.get("files"), snap.get("meta")
        validate_files(files)
        require(
            isinstance(meta, dict)
            and isinstance(meta.get("warnings", []), list)
            and fingerprint(files) == snap.get("fingerprint"),
            "Invalid or modified snapshot",
        )
    else:
        files, meta = load(args.target)
        if "://" not in args.target and not args.target.startswith("github.com/"):
            root = Path(args.target).expanduser()
            if root.is_file():
                root = root.parent
            protected.extend(root / k for k in files)
    if args.inspect is not None:
        if not args.inspect:
            print("SHA256", fingerprint(files))
            for key, contents in files.items():
                print(f"{len(contents.splitlines()):6}  {key}")
        else:
            require(args.inspect in files, "Unknown source. Use --inspect for a file list.")
            lines = files[args.inspect].splitlines()
            lo, hi = 1, len(lines)
            if args.span:
                parts = args.span.split(":")
                require(len(parts) == 2 and all(v.isdecimal() for v in parts), "Use --range N:M")
                lo, hi = map(int, parts)
                require(1 <= lo <= hi, "Use a positive, increasing line range")
            for n, line in enumerate(lines[lo - 1 : hi], lo):
                print(f"{n:5}  " + line.replace("\x1b", "\\x1b"))
        return
    if args.snapshot:
        doc = {"files": files, "meta": meta, "fingerprint": fingerprint(files)}
        outputs = [(args.snapshot, json.dumps(doc, ensure_ascii=False, indent=2) + "\n")]
        warnings = meta.get("warnings", [])
    else:
        graph = build(files, meta, read_json(args.graph) if args.graph else None)
        page = render(graph, {} if args.no_source else files, args.lang, args.view)
        outputs = [(args.out or Path("skill-graph.html"), page)]
        if args.json:
            outputs.append((args.json, json.dumps(graph, ensure_ascii=False, indent=2) + "\n"))
        warnings = graph["meta"]["warnings"]
    save(outputs, args.force, protected)
    for warning in warnings:
        print("Warning:", warning, file=sys.stderr)
    if not args.no_source:
        print(f"Includes {len(files)} source files. Review before sharing.", file=sys.stderr)


def main(argv=None):
    try:
        run(arguments(argv))
    except (ValueError, OSError, RecursionError) as exc:
        print(f"skill-to-graph: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
