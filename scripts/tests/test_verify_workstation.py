"""Unit tests for workstation onboarding verification script.

tags: [tests, onboarding, preflight]
routing_hints: [tests, verify_workstation, onboarding, preflight]
"""

from __future__ import annotations

import builtins
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from onboarding.verify_workstation import (
    CheckResult,
    _parse_semver,
    build_remediation_summary,
    check_ast_grep,
    check_core_harness_wiki,
    check_cpython,
    check_docker_noir,
    check_gh,
    check_git_identity,
    check_harness_cli,
    check_headroom,
    check_headless_browser,
    check_optional_extensions,
    check_python_dependencies,
    check_qmd,
    run_workstation_verification,
)


class TestVerifyWorkstation(unittest.TestCase):
    def test_parse_semver(self) -> None:
        self.assertEqual(_parse_semver("v20.11.0"), (20, 11, 0))
        self.assertEqual(_parse_semver("3.11.9"), (3, 11, 9))
        self.assertEqual(_parse_semver("2.49.0.windows.1"), (2, 49, 0))
        self.assertEqual(_parse_semver("0.45.3"), (0, 45, 3))
        self.assertIsNone(_parse_semver("invalid"))

    def test_check_cpython_current(self) -> None:
        res = check_cpython()
        self.assertEqual(res.status, "PASS")
        self.assertEqual(res.category, "runtime")
        self.assertTrue(res.required)
        self.assertIsNotNone(res.version)

    def test_check_git_identity_mocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            user_mem = root / "ai-tooling" / "memory" / "user" / "testuser"
            user_mem.mkdir(parents=True)

            with patch("onboarding.verify_workstation._run_cmd") as mock_cmd:
                mock_cmd.side_effect = [
                    (0, "Test User", ""),
                    (0, "test+testuser@example.com", ""),
                ]
                res = check_git_identity(root)
                self.assertEqual(res.status, "PASS")
                self.assertIn("Test User", res.details)
                self.assertIn("[present]", res.details)
                self.assertEqual(mock_cmd.call_args_list[0].args[0][1:4], ["-C", str(root), "config"])
                self.assertEqual(mock_cmd.call_args_list[1].args[0][1:4], ["-C", str(root), "config"])

    def test_build_remediation_summary(self) -> None:
        checks = [
            CheckResult("cpython", "runtime", True, "PASS"),
            CheckResult(
                "node",
                "runtime",
                True,
                "FAIL",
                remediation="Install Node.js 20+ LTS",
            ),
            CheckResult(
                "cloudflare",
                "extensions",
                False,
                "WARN",
                remediation="npm install -g cf",
            ),
        ]
        rems = build_remediation_summary(checks)
        self.assertEqual(len(rems), 2)
        self.assertIn("[node] Install Node.js 20+ LTS", rems)
        self.assertIn("[cloudflare] npm install -g cf", rems)

    def test_run_workstation_verification_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ok, checks = run_workstation_verification(Path(tmp))
            self.assertIsInstance(ok, bool)
            self.assertGreater(len(checks), 5)

    def test_check_headroom_version_gate(self) -> None:
        with patch("shutil.which", return_value="/mock/headroom"):
            # Command fails or times out
            with patch("onboarding.verify_workstation._run_cmd", return_value=(1, "", "command failed")):
                res = check_headroom()
                self.assertEqual(res.status, "FAIL")
                self.assertIn("Failed to query headroom version", res.details)

            # Version below minimum 0.35.0
            with patch("onboarding.verify_workstation._run_cmd", return_value=(0, "headroom, version 0.30.0", "")):
                res = check_headroom()
                self.assertEqual(res.status, "FAIL")
                self.assertIn("below required min 0.35.0", res.details)

            # Valid version
            with patch("onboarding.verify_workstation._run_cmd", return_value=(0, "headroom, version 0.40.0", "")):
                res = check_headroom()
                self.assertEqual(res.status, "PASS")
                self.assertEqual(res.version, "0.40.0")

    def test_check_ast_grep_version_gate(self) -> None:
        with patch("shutil.which", return_value="/mock/ast-grep"):
            # Command fails
            with patch("onboarding.verify_workstation._run_cmd", return_value=(1, "", "error")):
                res = check_ast_grep()
                self.assertEqual(res.status, "FAIL")

            # Version below minimum 0.40.0
            with patch("onboarding.verify_workstation._run_cmd", return_value=(0, "ast-grep 0.38.1", "")):
                res = check_ast_grep()
                self.assertEqual(res.status, "FAIL")
                self.assertIn("below required min 0.40.0", res.details)

            # Valid version
            with patch("onboarding.verify_workstation._run_cmd", return_value=(0, "ast-grep 0.45.3", "")):
                res = check_ast_grep()
                self.assertEqual(res.status, "PASS")
                self.assertEqual(res.version, "0.45.3")

    def test_check_gh_required_attribute_consistency(self) -> None:
        # When missing
        with patch("shutil.which", return_value=None):
            res = check_gh()
            self.assertFalse(res.required)
            self.assertEqual(res.status, "WARN")

        # When present and authenticated
        with patch("shutil.which", return_value="/mock/gh"):
            with patch("onboarding.verify_workstation._run_cmd", return_value=(0, "Logged in to github.com account test", "")):
                res = check_gh()
                self.assertFalse(res.required)
                self.assertEqual(res.status, "PASS")

    def test_check_python_dependencies_required_and_optional_alignment(self) -> None:
        real_import = builtins.__import__

        def fake_import(name: str, globals=None, locals=None, fromlist=(), level=0):
            if name in {"cryptography", "prompt_toolkit", "h2"}:
                raise ImportError(f"missing {name}")
            if name in {"yaml", "pytest", "requests", "rich", "trafilatura", "readability", "markdownify", "httpx"}:
                mod = unittest.mock.MagicMock()
                mod.__version__ = "1.2.3"
                return mod
            return real_import(name, globals, locals, fromlist, level)

        with patch("importlib.import_module", side_effect=lambda n: fake_import(n)):
            with patch("builtins.__import__", side_effect=fake_import):
                checks = {c.name: c for c in check_python_dependencies()}

        for req_name in ("pyyaml", "pytest", "requests"):
            self.assertTrue(checks[req_name].required)
            self.assertEqual(checks[req_name].status, "PASS")

        self.assertFalse(checks["cryptography"].required)
        self.assertEqual(checks["cryptography"].status, "WARN")
        self.assertFalse(checks["rich"].required)
        self.assertEqual(checks["rich"].status, "PASS")
        self.assertFalse(checks["prompt_toolkit"].required)
        self.assertEqual(checks["prompt_toolkit"].status, "WARN")
        self.assertFalse(checks["web_distillation"].required)
        self.assertEqual(checks["web_distillation"].status, "PASS")
        self.assertIn("HTTP/1.1", checks["web_distillation"].details)

    def test_check_python_dependencies_missing_required_and_web(self) -> None:
        real_import = builtins.__import__

        def fake_import(name: str, globals=None, locals=None, fromlist=(), level=0):
            if name in {"pytest", "requests", "trafilatura"}:
                raise ImportError(f"missing {name}")
            if name in {"yaml", "cryptography", "rich", "prompt_toolkit", "readability", "markdownify", "httpx", "h2"}:
                mod = unittest.mock.MagicMock()
                mod.__version__ = "2.0.0"
                return mod
            return real_import(name, globals, locals, fromlist, level)

        with patch("importlib.import_module", side_effect=lambda n: fake_import(n)):
            with patch("builtins.__import__", side_effect=fake_import):
                checks = {c.name: c for c in check_python_dependencies()}

        self.assertTrue(checks["pytest"].required)
        self.assertEqual(checks["pytest"].status, "FAIL")
        self.assertTrue(checks["requests"].required)
        self.assertEqual(checks["requests"].status, "FAIL")
        self.assertFalse(checks["web_distillation"].required)
        self.assertEqual(checks["web_distillation"].status, "WARN")
        self.assertIn("trafilatura", checks["web_distillation"].details)

    def test_check_harness_cli_native_and_wrapper_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("shutil.which", return_value="/usr/local/bin/harness"):
                with patch("onboarding.verify_workstation._run_cmd", return_value=(0, "harness version 0.3.1", "")):
                    res = check_harness_cli(root)
                    self.assertFalse(res.required)
                    self.assertEqual(res.status, "PASS")
                    self.assertEqual(res.version, "0.3.1")

            # Missing binary, wrapper present
            (root / "harness.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
            with patch("shutil.which", return_value=None):
                res = check_harness_cli(root)
                self.assertEqual(res.status, "PASS")
                self.assertIn("harness.sh", res.details)

            # Neither binary nor wrapper
            (root / "harness.sh").unlink()
            with patch("shutil.which", return_value=None):
                res = check_harness_cli(root)
                self.assertEqual(res.status, "WARN")

    def test_check_headless_browser_and_docker_noir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_chrome = Path(tmp) / "chrome.exe"
            fake_chrome.write_text("", encoding="utf-8")
            with patch.dict(os.environ, {"CHROME_BIN": str(fake_chrome)}, clear=False):
                res = check_headless_browser()
                self.assertFalse(res.required)
                self.assertEqual(res.status, "PASS")
                self.assertEqual(res.path, str(fake_chrome))

        with patch.dict(os.environ, {"CHROME_BIN": "", "CHROME_PATH": "", "EDGE_BIN": "", "EDGE_PATH": ""}, clear=False):
            with patch("shutil.which", return_value=None), patch("os.path.isfile", return_value=False):
                res = check_headless_browser()
                self.assertEqual(res.status, "WARN")

        with patch("shutil.which", side_effect=lambda name: "/usr/bin/docker" if name == "docker" else None):
            with patch("onboarding.verify_workstation._run_cmd", return_value=(0, "Docker version 27.1.1", "")):
                res = check_docker_noir()
                self.assertEqual(res.status, "PASS")
                self.assertEqual(res.version, "27.1.1")

        with patch("shutil.which", return_value=None):
            res = check_docker_noir()
            self.assertEqual(res.status, "WARN")

    def test_check_core_harness_wiki_and_optional_extensions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            repo_root = parent / "ai-router"
            repo_root.mkdir()
            wiki_dir = parent / "core-harness-wiki"
            (wiki_dir / "docs").mkdir(parents=True)

            with patch.dict(os.environ, {"CORE_HARNESS_WIKI_SOURCE": ""}, clear=False):
                res = check_core_harness_wiki(repo_root)
                self.assertFalse(res.required)
                self.assertEqual(res.status, "PASS")
                self.assertEqual(res.path, str(wiki_dir))

            def fake_which(name: str) -> str | None:
                mapping = {
                    "terraform": "/usr/bin/terraform",
                    "bifrost": "/usr/bin/bifrost",
                    "mmdc": "/usr/bin/mmdc",
                    "mmdc.cmd": "/usr/bin/mmdc.cmd",
                    "ffmpeg": "/usr/bin/ffmpeg",
                }
                return mapping.get(name)

            with patch("shutil.which", side_effect=fake_which):
                with patch("onboarding.verify_workstation._run_cmd", return_value=(0, "v1.9.5", "")):
                    exts = {c.name: c for c in check_optional_extensions(repo_root)}

            for ext_name in ("terraform", "bifrost", "mmdc", "ffmpeg", "core_harness_wiki"):
                self.assertFalse(exts[ext_name].required)
                self.assertEqual(exts[ext_name].status, "PASS")

    def test_check_ast_grep_no_sg_collision_and_user_scripts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            scripts_dir = Path(tmp) / "Scripts"
            scripts_dir.mkdir()
            bin_name = "ast-grep.exe" if sys.platform == "win32" else "ast-grep"
            fake_bin = scripts_dir / bin_name
            fake_bin.write_text("", encoding="utf-8")

            # shutil.which('sg') should never be queried when 'ast-grep' is absent
            seen_which: list[str] = []

            def fake_which(name: str) -> str | None:
                seen_which.append(name)
                return "/usr/bin/sg" if name == "sg" else None

            with patch("shutil.which", side_effect=fake_which):
                with patch("sysconfig.get_path", return_value=str(scripts_dir)):
                    with patch("onboarding.verify_workstation._run_cmd", return_value=(0, "ast-grep 0.45.3", "")):
                        res = check_ast_grep()

            self.assertNotIn("sg", seen_which)
            self.assertEqual(res.status, "PASS")
            self.assertEqual(res.path, str(fake_bin))

    def test_check_qmd_worktree_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root_repo = Path(tmp) / "ai-router"
            worktree_root = root_repo / "scratch" / "worktrees" / "test-slug"
            worktree_root.mkdir(parents=True)
            qmd_dir = root_repo / ".qmd"
            qmd_dir.mkdir()
            (qmd_dir / "index.sqlite").write_bytes(b"SQLite format 3\x00" + b"\x00" * 1024)
            empty_home = Path(tmp) / "home"
            empty_home.mkdir()

            with patch("shutil.which", return_value="/mock/qmd"):
                with patch("onboarding.verify_workstation._run_cmd", return_value=(0, "2.8.3", "")):
                    with patch("pathlib.Path.home", return_value=empty_home):
                        with patch.dict(os.environ, {"LOCALAPPDATA": str(empty_home), "XDG_CACHE_HOME": str(empty_home)}):
                            res = check_qmd(worktree_root)

            self.assertEqual(res.status, "PASS")
            self.assertIn("healthy", res.details)

    def test_broken_or_blocked_optional_probes_return_warn(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("shutil.which", return_value="/usr/local/bin/harness"):
                with patch("onboarding.verify_workstation._run_cmd", return_value=(127, "", "blocked by SAC")):
                    res = check_harness_cli(root)
                    self.assertEqual(res.status, "WARN")
                    self.assertIn("probe failed", res.details)

            with patch("shutil.which", return_value="/usr/bin/docker"):
                with patch("onboarding.verify_workstation._run_cmd", return_value=(124, "", "Command timed out")):
                    res = check_docker_noir()
                    self.assertEqual(res.status, "WARN")
                    self.assertIn("probe failed", res.details)

            with patch("shutil.which", side_effect=lambda name: f"/usr/bin/{name}" if name in {"terraform", "ffmpeg"} else None):
                with patch("onboarding.verify_workstation._run_cmd", return_value=(1, "", "exec error")):
                    exts = {c.name: c for c in check_optional_extensions(root)}
                    self.assertEqual(exts["terraform"].status, "WARN")
                    self.assertIn("probe failed", exts["terraform"].details)
                    self.assertEqual(exts["ffmpeg"].status, "WARN")
                    self.assertIn("probe failed", exts["ffmpeg"].details)


if __name__ == "__main__":
    unittest.main()
