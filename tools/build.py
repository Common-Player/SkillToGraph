"""Regenerate the public example and package the installable skill. No uploads."""

import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/skill-to-graph"
EXAMPLE = ROOT / "examples/release-notes"
# Package implementation files only. Keep local outputs, caches and fixtures private.
INCLUDE = [
    "SKILL.md",
    "agents/openai.yaml",
    "references/graph.md",
    "scripts/skill_to_graph.py",
    "scripts/stg/*.py",
    "assets/*.js",
    "assets/reader.html",
    "assets/reader.css",
    "assets/vendor/dagre.min.js",
    "assets/vendor/*.LICENSE",
]


def run():
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    archive = dist / "skill-to-graph.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for pattern in INCLUDE:
            paths = sorted(SKILL.glob(pattern))
            if not paths:
                raise FileNotFoundError(pattern)
            for path in paths:
                if path.is_symlink() or not path.resolve().is_relative_to(SKILL):
                    raise ValueError(f"Refusing to package {path}")
                info = zipfile.ZipInfo(path.relative_to(SKILL.parent).as_posix())
                info.external_attr = 0o100644 << 16
                z.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    print(archive, flush=True)
    # Build with the ZIP itself, so an absent asset will fail the release check.
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)
        cli = Path(tmp) / SKILL.name / "scripts/skill_to_graph.py"
        # The public page embeds only the three files from the example.
        example = Path(tmp) / EXAMPLE.name
        for name in ("SKILL.md", "scripts/group.py", "references/writing.md"):
            dest = example / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(EXAMPLE / name, dest)
        subprocess.run(
            [
                sys.executable,
                str(cli),
                str(example),
                "--graph",
                str(EXAMPLE.with_suffix(".graph.json")),
                "-o",
                str(ROOT / "docs/release-notes.html"),
                "--force",
            ],
            check=True,
        )
        subprocess.run(
            [
                sys.executable,
                str(cli),
                str(Path(tmp) / SKILL.name),
                "--lang",
                "zh",
                "--graph",
                str(ROOT / "examples/self.zh.graph.json"),
                "-o",
                str(ROOT / "docs/self.zh.html"),
                "--force",
            ],
            check=True,
        )


if __name__ == "__main__":
    run()
