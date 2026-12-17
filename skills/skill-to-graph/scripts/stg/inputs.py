"""Read a bounded, in-memory snapshot. Never import, run or unpack target files."""

import io
import json
import os
import re
import stat
import zipfile
import zlib
from collections import Counter
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

_ENTRY = "SKILL.md"
_MAX_ZIP = 32 * 1024 * 1024
_MAX_FILE = 256 * 1024
_MAX_BYTES = 4 * 1024 * 1024
_READ_BUDGET = 4 * _MAX_BYTES  # Includes files rejected after decoding.
_MAX_FILES = 256
_MAX_ENTRIES = 50_000
_IGNORE = {"node_modules", "__pycache__", "venv", "vendor", "dist", "build", "target"}
_FORMATS = set(
    """
    md mdx markdown rst txt org adoc prompt
    py pyi js jsx ts tsx mjs cjs sh zsh bash fish ps1 bat cmd go rs rb php lua
    java kt scala c cc cpp h hpp cs swift r pl sql graphql html css scss
    yaml yml toml json jsonc xml j2 jinja jinja2 tmpl
""".split()
)
_SENSITIVE = re.compile(
    r"(?:^|[_.-])(?:credentials?|secrets?|tokens?|passwords?|passwd|api[_-]?keys?|"
    r"(?:private|access)[_-]?keys?|id_(?:rsa|dsa|ecdsa|ed25519)|kubeconfig|"
    r"auth|oauth|env|config|settings)(?:$|[_.-])",
    re.IGNORECASE,
)
_PRIVATE_KEY = re.compile(rb"-----BEGIN [^-\r\n]{0,40}PRIVATE KEY-----")
_CREDENTIAL = re.compile(
    r"""
    (?<![a-z0-9])(
        authorization["']?[ \t]*[:=][ \t]*["']?(?:bearer|basic)[ \t]+
      | (?:(?:(?:access|api|auth|bearer|refresh|secret)[_-]?)?token
        |api[_-]?key|(?:client|api)[_-]?secret|secret[_-]?access[_-]?key
        |passw(?:or)?d|signature)["']?[ \t]*[:=][ \t]*
    )
    ("[^"\r\n]*"|'[^'\r\n]*'|[^\s"'\x60<>;&,\])}]+)
""",
    re.IGNORECASE | re.ASCII | re.VERBOSE,
)
_KNOWN_TOKEN = re.compile(
    r"(?<![a-zA-Z0-9])(?:sk-|github_pat_|gh[pousr]_|xox[baprs]-)[a-zA-Z0-9_-]{20,}"
)
_ARCHIVE_HOST = "codeload.github.com"


def _mask(text):
    """Best-effort masking of literal values. Keep line numbers and variable references."""

    def replace(match):
        prefix, raw = match.groups()
        wrapper = raw[0] if raw[0] in "\"'" else ""
        value = raw[1:-1] if wrapper else raw
        if len(value) < 12 or value.lower().startswith(
            ("$", "{", "<", "your_", "your-", "process.env.", "os.environ", "os.getenv")
        ):
            return match[0]
        return prefix + wrapper + "[REDACTED]" + wrapper

    return _KNOWN_TOKEN.sub("[REDACTED]", _CREDENTIAL.sub(replace, text))


def _generated(text):
    if text.startswith("<!doctype html>\n<!-- SkillToGraph -->"):
        return True
    if text.startswith("{") and '"fingerprint"' in text:
        try:
            obj = json.loads(text)
        except (ValueError, RecursionError):
            return False
        return "fingerprint" in obj and (
            ("files" in obj and "meta" in obj) or (obj.get("version") == 1 and "name" in obj)
        )
    return False


def _valid(part):
    return (
        bool(part)
        and part not in (".", "..")
        and not re.search(r"[/\\\x00-\x1f\x7f\ud800-\udfff]", part)
    )


def _excluded(part):
    return part.startswith(".") or part.lower() in _IGNORE or not _valid(part)


def _is_source(name):
    base = name.rsplit("/", 1)[-1]
    return (
        base.lower().rsplit(".", 1)[-1] in _FORMATS
        or base.lower() in ("makefile", "dockerfile")
        or ("." not in base and name.startswith(("bin/", "scripts/")))
    )


def _missing(candidates):
    folders = sorted(n[: -len(_ENTRY) - 1] for n in candidates if n.endswith("/" + _ENTRY))
    if not folders:
        raise ValueError("No SKILL.md found. Choose a skill directory or its SKILL.md.")
    choices = ", ".join(folders[:8]) + (" …" if len(folders) > 8 else "")
    raise ValueError(f"No top-level SKILL.md. Choose a skill directory instead: {choices}")


def _collect(candidates, read, origin, **metadata):
    """Candidates map relative names to Path/ZipInfo objects. Read only after filtering."""
    if _ENTRY not in candidates:
        _missing(candidates)
    files, skipped = {}, Counter()
    total = inspected = masked = 0
    for name in sorted(candidates, key=lambda n: (n != _ENTRY, n.count("/"), n)):
        if not _is_source(name) or any(_excluded(part) for part in name.split("/")):
            continue
        if any(_SENSITIVE.search(part) for part in name.split("/")):
            skipped["sensitive filename"] += 1
            continue
        if len(files) >= _MAX_FILES or total >= _MAX_BYTES or inspected >= _READ_BUDGET:
            skipped["snapshot limit"] += 1
            continue
        try:
            data = read(candidates[name])
            inspected += len(data)
            if len(data) > _MAX_FILE:
                raise ValueError("over 256 KiB")
            if total + len(data) > _MAX_BYTES:
                raise ValueError("snapshot limit")
            if b"\x00" in data:
                raise ValueError("binary data")
            if _PRIVATE_KEY.search(data):
                raise ValueError("private key marker")
            try:
                text = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
            except UnicodeDecodeError:
                raise ValueError("invalid UTF-8") from None
            if name == _ENTRY and not text.strip():
                raise ValueError("empty file")
        except (OSError, ValueError) as exc:
            reason = "unreadable file" if isinstance(exc, OSError) else str(exc)
            if name == _ENTRY:
                raise ValueError(f"Cannot use SKILL.md ({reason}).") from exc
            skipped[reason] += 1
            continue
        if name != _ENTRY and _generated(text):
            continue
        files[name] = _mask(text)
        masked += files[name] != text
        total += len(data)
    warnings = [f"Skipped {count} source file(s): {reason}." for reason, count in skipped.items()]
    if masked:
        warnings.append(
            f"Masked possible credentials in {masked} source file(s). Check before sharing."
        )
    return files, {"origin": origin, "warnings": warnings, **metadata}


def _local(path):
    if path.is_symlink():
        raise ValueError("Choose the skill itself instead of a symbolic link.")
    if path.is_file() and path.name == _ENTRY:
        path = path.parent
    if not path.is_dir():
        raise ValueError("Choose an existing skill directory or SKILL.md file.")
    root = path.resolve()
    candidates = {}
    count = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        count += len(dirs) + len(files)
        if count > _MAX_ENTRIES:
            raise ValueError("Too many directory entries. Choose a narrower skill directory.")
        dirs[:] = [d for d in dirs if not _excluded(d)]
        for filename in files:
            if _excluded(filename):
                continue
            file = Path(directory) / filename
            name = file.relative_to(root).as_posix()
            if _is_source(name) and not file.is_symlink() and file.is_file():
                candidates[name] = file

    def read(file):
        if file.is_symlink() or not file.resolve().is_relative_to(root):
            raise ValueError("symbolic link")
        with file.open("rb") as stream:
            if os.fstat(stream.fileno()).st_size > _MAX_FILE:
                raise ValueError("over 256 KiB")
            return stream.read(_MAX_FILE + 1)

    return _collect(candidates, read, root.name if _valid(root.name) else "skill")


class _GitHubOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        dest = urlsplit(newurl)
        if dest.scheme != "https" or dest.netloc.lower() != _ARCHIVE_HOST:
            raise ValueError("Refused a redirect outside GitHub's archive service.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _parse_url(target):
    url = urlsplit(target)
    if url.scheme != "https" or url.netloc.lower() != "github.com":
        raise ValueError("Remote input must be an https://github.com/owner/repo URL.")
    parts = [unquote(p, errors="strict") for p in url.path.strip("/").split("/")]
    if len(parts) < 2 or not all(
        _valid(p) and re.fullmatch(r"[a-zA-Z0-9_.-]{1,100}", p) for p in parts[:2]
    ):
        raise ValueError("Expected a GitHub owner and repository name.")
    repo = parts[1].removesuffix(".git")
    if not _valid(repo):
        raise ValueError("Invalid GitHub repository name.")
    ref, folders = "HEAD", []
    if len(parts) > 2:
        if len(parts) < 4 or parts[2] not in ("tree", "blob"):
            raise ValueError("Use the GitHub repository, tree or SKILL.md blob URL.")
        ref, folders = parts[3], parts[4:]
        if not all(_valid(p) for p in ref.split("/") + folders):
            raise ValueError("Invalid GitHub reference or skill path.")
        if folders and folders[-1] == _ENTRY:
            folders.pop()
        elif parts[2] == "blob":
            raise ValueError("For a GitHub file URL, select SKILL.md.")
    return f"{parts[0]}/{repo}", ref, "/".join(folders)


def _download(repo, ref):
    address = f"https://{_ARCHIVE_HOST}/{repo}/zip/{quote(ref)}"
    try:
        with build_opener(_GitHubOnly()).open(address, timeout=20) as response:
            data = response.read(_MAX_ZIP + 1)
    except HTTPError as exc:
        exc.close()
        raise ValueError(
            f"GitHub returned HTTP {exc.code}. Check the public repository and ref "
            "or use a local copy."
        ) from exc
    except (HTTPException, OSError) as exc:
        raise ValueError(
            "Could not download from GitHub. Check connectivity or use a local copy."
        ) from exc
    if len(data) > _MAX_ZIP:
        raise ValueError("GitHub archive exceeds 32 MiB. Use a local copy of the skill.")
    return data


def _github(target):
    repo, ref, folder = _parse_url(target)
    prefix = folder + "/" if folder else ""
    data = _download(repo, ref)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if len(archive.infolist()) > _MAX_ENTRIES:
                raise ValueError("Too many ZIP entries. Use a local copy of the skill.")
            candidates = {}
            for item in archive.infolist():
                # GitHub prefixes all entries with the repository and revision.
                _, _, relative = item.filename.partition("/")
                if not relative.startswith(prefix) or item.is_dir():
                    continue
                if stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG):
                    continue
                name = relative[len(prefix) :]
                if all(_valid(part) for part in name.split("/")):
                    candidates[name] = item

            def read(item):
                if item.file_size > _MAX_FILE:
                    raise ValueError("over 256 KiB")
                with archive.open(item) as stream:
                    return stream.read(_MAX_FILE + 1)

            commit = (
                archive.comment.decode() if re.fullmatch(rb"[a-f0-9]{40}", archive.comment) else ref
            )
            url = f"https://github.com/{repo}/blob/{quote(commit)}/{quote(prefix)}"
            return _collect(candidates, read, f"{repo}/{folder}".rstrip("/"), url=url)
    except (zipfile.BadZipFile, zlib.error, RuntimeError, EOFError, OSError) as exc:
        raise ValueError("Could not read the GitHub ZIP archive. Try a local copy.") from exc


def load(target: str) -> tuple[dict[str, str], dict]:
    """Load a local directory, SKILL.md or public GitHub skill into a text snapshot."""
    target = os.fspath(target)
    if not target:
        raise ValueError("Provide a skill directory, SKILL.md or GitHub URL.")
    if target.lower().startswith("github.com/"):
        target = "https://" + target
    if "://" in target:
        return _github(target)
    try:
        return _local(Path(target).expanduser())
    except (OSError, RuntimeError, RecursionError) as exc:
        raise ValueError("Cannot read that local path. Check access and symbolic links.") from exc
