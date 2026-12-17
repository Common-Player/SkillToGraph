"""Input boundary tests. No GitHub access is needed to run these."""

import io
import stat
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills" / "skill-to-graph" / "scripts")
)
from stg import inputs


def archive():
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w") as z:
        z.comment = b"2" * 40
        z.writestr("example-HEAD/.github/skills/demo/SKILL.md", "# Demo\n")
        z.writestr("example-HEAD/.github/skills/demo/scripts/main.py", "raise RuntimeError")
        z.writestr("example-HEAD/.github/skills/demo/scripts/../unsafe.py", "outside")
        z.writestr("example-HEAD/.github/skills/demo/.env", "hidden")
        z.writestr("example-HEAD/.github/skills/demo/config.yaml", "secret")
        link = zipfile.ZipInfo("example-HEAD/.github/skills/demo/link.md")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        z.writestr(link, "outside")
        z.writestr("example-HEAD/.github/skills/demo-other/SKILL.md", "other")
    return payload.getvalue()


class LocalInputTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / ".github" / "skills" / "demo"
        self.root.mkdir(parents=True)
        self.entry = self.root / "SKILL.md"
        self.entry.write_bytes(b"\xef\xbb\xbf# Demo\r\n\rHi!\n")

    def put(self, name, data):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)

    def test_directory_and_file_snapshots(self):
        for name in ("assets/a.html", "assets/b.js", "assets/c.css", "scripts/go", "bin/ku"):
            self.put(name, b"source")
        self.put("references/问题.md", "规则".encode())
        files, meta = inputs.load(str(self.root))
        self.assertEqual(inputs.load(str(self.entry)), (files, meta))
        self.assertEqual(meta, {"origin": "demo", "warnings": []})
        self.assertEqual(files["SKILL.md"], "# Demo\n\nHi!\n")
        self.assertEqual(files["references/问题.md"], "规则")
        self.assertEqual(len(files), 7)

    def test_hidden_sensitive_binary_and_links(self):
        for path in (
            ".env",
            ".git/credentials.md",
            "node_modules/a.js",
            "secrets/api.py",
            "credentials.json",
            "config.local.yaml",
            "scripts/my_token.py",
            "image.png",
        ):
            self.put(path, b"excluded")
        self.put("assets/key.txt", b"-----BEGIN RSA PRIVATE KEY-----")
        self.put("scripts/binary", b"\x00\x01")
        self.put("references/legacy.md", b"\xff")
        outside = self.root.parent / "outside"
        outside.mkdir()
        (outside / "a.md").write_text("private", encoding="utf-8")
        try:
            (self.root / "docs").symlink_to(outside, target_is_directory=True)
            (self.root / "link.md").symlink_to(outside / "a.md")
        except OSError:
            pass  # Creating links requires elevated privileges on some platforms.
        files, meta = inputs.load(str(self.root))
        self.assertEqual(list(files), ["SKILL.md"])
        self.assertTrue(meta["warnings"])
        self.assertNotIn("secrets/api.py", repr(meta))

    def test_file_count_and_byte_limits_preserve_entry(self):
        self.put("AAA.md", b"12345")
        self.put("BBB.md", b"12")
        self.put("CCC.md", b"x" * (inputs._MAX_FILE + 1))
        with patch.object(inputs, "_MAX_FILES", 1):
            self.assertEqual(list(inputs.load(str(self.root))[0]), ["SKILL.md"])
        with patch.object(inputs, "_MAX_BYTES", self.entry.stat().st_size + 2):
            files, _ = inputs.load(str(self.root))
            self.assertEqual(list(files), ["SKILL.md", "BBB.md"])
        _, meta = inputs.load(str(self.root))
        self.assertTrue(any("over 256 KiB" in msg for msg in meta["warnings"]))

    def test_mask_literal_credentials_but_preserve_variables_and_lines(self):
        fake = "a" * 248
        samples = [
            f"https://example.org/file?accessToken={fake}&mode=read",
            f"curl 'https://example.org/?token={fake}&signature={fake}'",
            f"curl -H 'Authorization: Bearer {fake}'",
            f'{{"apiKey": "{fake}", "password": "{fake}"}}',
            f"export PROVIDER_API_KEY={fake}",
            f"export GITHUB_TOKEN=ghp_{fake}",
        ]
        examples = [
            'curl -H "Authorization: Bearer $API_ACCESS_TOKEN"',
            "tool --token=${MY_ACCESS_TOKEN} --password=<YOUR_PASSWORD>",
            'API_KEY = os.environ["MY_API_KEY"]',
            "token = process.env.ACCESS_TOKEN",
            "password=YOUR_PASSWORD --token=short",
        ]
        raw = "\n".join(samples + examples)
        self.put("references/export_sheet.md", raw.encode())
        files, meta = inputs.load(str(self.root))
        masked = files["references/export_sheet.md"]
        self.assertEqual(masked.count("\n"), raw.count("\n"))
        self.assertIn("accessToken=[REDACTED]&mode=read", masked)
        self.assertNotIn(fake, masked)
        self.assertIn("\n".join(examples), masked)
        self.assertIn("Masked", str(meta["warnings"]))

    def test_avoid_recursively_embedding_own_reports(self):
        self.put("report.html", b"<!doctype html>\r\n<!-- SkillToGraph -->\r\n")
        self.put("graph.json", b'{"version":1,"name":"demo","fingerprint":"abc"}')
        self.put("snapshot.json", b'{"files":{},"meta":{},"fingerprint":"abc"}')
        self.put("assets/demo.html", b"<!doctype html>\n<body></body>")
        self.put("assets/demo.json", b'{"fingerprint":"abc"}')
        files, _ = inputs.load(str(self.root))
        self.assertEqual(set(files), {"SKILL.md", "assets/demo.html", "assets/demo.json"})

    def test_missing_and_invalid_entry(self):
        with self.assertRaisesRegex(ValueError, "demo"):
            inputs.load(str(self.root.parent))
        for data in (b"", b"\xff", b"\0", b"a" * (inputs._MAX_FILE + 1)):
            self.entry.write_bytes(data)
            with self.subTest(data=data[:4]), self.assertRaisesRegex(ValueError, "SKILL.md"):
                inputs.load(str(self.entry))


class GitHubInputTest(unittest.TestCase):
    def test_tree_blob_and_commit_permalink(self):
        with patch.object(inputs, "_download", return_value=archive()) as fetch:
            a = inputs.load("https://github.com/acme/example/tree/main/.github/skills/demo")
            fetch.assert_called_once_with("acme/example", "main")
            b = inputs.load("github.com/acme/example/blob/main/.github/skills/demo/SKILL.md#L3")
        self.assertEqual(a, b)
        files, meta = a
        self.assertEqual(set(files), {"SKILL.md", "scripts/main.py"})
        self.assertEqual(meta["origin"], "acme/example/.github/skills/demo")
        self.assertEqual(
            meta["url"],
            "https://github.com/acme/example/blob/" + "2" * 40 + "/.github/skills/demo/",
        )

    def test_repository_and_encoded_ref(self):
        with patch.object(inputs, "_download", return_value=archive()) as fetch:
            with self.assertRaisesRegex(ValueError, ".github/skills/demo"):
                inputs.load("https://github.com/acme/example.git")
            fetch.assert_called_once_with("acme/example", "HEAD")
            inputs.load("https://github.com/acme/example/tree/feat%2Fv2/.github/skills/demo")
            fetch.assert_called_with("acme/example", "feat/v2")

    def test_single_skill_repository(self):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as z:
            z.writestr("project-HEAD/SKILL.md", "# Hello")
            z.writestr("project-HEAD/.github/other.md", "excluded")
        with patch.object(inputs, "build_opener") as opener:
            opener.return_value.open.return_value = io.BytesIO(data.getvalue())
            files, meta = inputs.load("https://github.com/acme/project")
            self.assertEqual(files, {"SKILL.md": "# Hello"})
            self.assertEqual(meta["origin"], "acme/project")
            opener.return_value.open.assert_called_once_with(
                "https://codeload.github.com/acme/project/zip/HEAD", timeout=20
            )

    def test_reject_invalid_urls_before_fetch(self):
        for target in (
            "http://github.com/acme/example",
            "https://github.com.evil.example/acme/example",
            "https://user:password@github.com/acme/example",
            "https://github.com/acme/example/tree/main/%2E%2E/demo",
            "https://github.com/acme/example/tree/..%2Fmain/demo",
            "https://github.com/acme/example/blob/main/other.py",
            "https://github.com/acme%2Fother/example",
            "file:///tmp/read-me",
        ):
            with self.subTest(target=target), patch.object(inputs, "_download") as fetch:
                with self.assertRaises(ValueError):
                    inputs.load(target)
                fetch.assert_not_called()

    def test_reject_unsafe_redirects(self):
        for location in ("https://example.com", "http://codeload.github.com/acme"):
            with self.subTest(location=location), self.assertRaisesRegex(ValueError, "redirect"):
                inputs._GitHubOnly().redirect_request(None, None, 302, "", {}, location)

    def test_bad_large_and_unavailable_archive(self):
        target = "https://github.com/acme/example"
        with patch.object(inputs, "build_opener") as opener:
            opener.return_value.open.return_value = io.BytesIO(b"html")
            with self.assertRaisesRegex(ValueError, "ZIP"):
                inputs.load(target)
            opener.return_value.open.return_value = io.BytesIO(b"large")
            with patch.object(inputs, "_MAX_ZIP", 3), self.assertRaisesRegex(ValueError, "exceeds"):
                inputs.load(target)
            opener.return_value.open.side_effect = HTTPError(target, 404, "missing", {}, None)
            with self.assertRaisesRegex(ValueError, "HTTP 404"):
                inputs.load(target)
