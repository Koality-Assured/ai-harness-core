"""Verify workstation onboarding prerequisites and host readiness.

tags: [onboarding, preflight, python, tooling]
routing_hints: [verify_workstation, onboarding, preflight, tools]
"""

from __future__ import annotations

import argparse
import importlib.metadata
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import sysconfig
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SCRIPTS = Path(__file__).resolve().parents[1]
_LIB = _SCRIPTS / "_lib"
for _p in (str(_SCRIPTS), str(_LIB)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:
    from paths import REPO_ROOT
except ImportError:
    REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class CheckResult:
    name: str
    category: str
    required: bool
    status: str  # "PASS", "FAIL", "WARN"
    version: str | None = None
    path: str | None = None
    details: str | None = None
    remediation: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _run_cmd(cmd: list[str], timeout: float = 3.0) -> tuple[int, str, str]:
    """Execute command safely with timeout and bounded text output."""
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            encoding="utf-8",
            errors="replace",
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except (FileNotFoundError, OSError) as exc:
        return 127, "", str(exc)
    except subprocess.TimeoutExpired:
        return 124, "", "Command timed out"


def _parse_semver(text: str) -> tuple[int, int, int] | None:
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text)
    if not m:
        return None
    major = int(m.group(1))
    minor = int(m.group(2))
    patch = int(m.group(3)) if m.group(3) else 0
    return major, minor, patch


# --- Check Implementations ---


def check_cpython() -> CheckResult:
    impl = platform.python_implementation()
    version_str = platform.python_version()
    major, minor, _ = sys.version_info[:3]
    exe = sys.executable

    # Detect WindowsApps stub
    if "windowsapps" in exe.lower():
        return CheckResult(
            name="cpython",
            category="runtime",
            required=True,
            status="FAIL",
            version=version_str,
            path=exe,
            details="Python resolved to Windows Store stub (WindowsApps); real CPython required.",
            remediation="Disable App Execution Aliases for python.exe in Windows Settings and install real CPython 3.11+ from python.org.",
        )

    if impl != "CPython":
        return CheckResult(
            name="cpython",
            category="runtime",
            required=True,
            status="FAIL",
            version=version_str,
            path=exe,
            details=f"Interpreter is {impl}; CPython 3.11+ is required.",
            remediation="Install official CPython 3.11+ (3.13 recommended) from python.org.",
        )

    if (major, minor) < (3, 11):
        return CheckResult(
            name="cpython",
            category="runtime",
            required=True,
            status="FAIL",
            version=version_str,
            path=exe,
            details=f"Python version {version_str} is below minimum 3.11.",
            remediation="Upgrade Python to 3.11+ (3.13 recommended).",
        )

    return CheckResult(
        name="cpython",
        category="runtime",
        required=True,
        status="PASS",
        version=version_str,
        path=exe,
        details=f"CPython {version_str} (standard interpreter)",
    )


def check_node() -> CheckResult:
    node_exe = shutil.which("node")
    if not node_exe:
        return CheckResult(
            name="node",
            category="runtime",
            required=True,
            status="FAIL",
            details="Node.js executable not found on PATH.",
            remediation="Install Node.js 20+ LTS from https://nodejs.org/.",
        )

    rc, out, _ = _run_cmd([node_exe, "--version"])
    v = _parse_semver(out)
    if rc != 0 or not v:
        return CheckResult(
            name="node",
            category="runtime",
            required=True,
            status="FAIL",
            path=node_exe,
            details=f"Failed to query node version: {out}",
            remediation="Reinstall Node.js 20+ LTS.",
        )

    if v[0] < 20:
        return CheckResult(
            name="node",
            category="runtime",
            required=True,
            status="FAIL",
            version=out,
            path=node_exe,
            details=f"Node.js version {out} is below minimum v20.",
            remediation="Upgrade Node.js to v20+ LTS.",
        )

    return CheckResult(
        name="node",
        category="runtime",
        required=True,
        status="PASS",
        version=out.lstrip("v"),
        path=node_exe,
        details=f"Node.js {out}",
    )


def check_git() -> CheckResult:
    git_exe = shutil.which("git")
    if not git_exe:
        return CheckResult(
            name="git",
            category="vcs",
            required=True,
            status="FAIL",
            details="Git executable not found on PATH.",
            remediation="Install Git 2.40+ from https://git-scm.com/.",
        )

    rc, out, _ = _run_cmd([git_exe, "--version"])
    v = _parse_semver(out)
    if rc != 0 or not v:
        return CheckResult(
            name="git",
            category="vcs",
            required=True,
            status="FAIL",
            path=git_exe,
            details=f"Failed to parse git version: {out}",
            remediation="Reinstall Git.",
        )

    if (v[0], v[1]) < (2, 40):
        return CheckResult(
            name="git",
            category="vcs",
            required=True,
            status="FAIL",
            version=f"{v[0]}.{v[1]}.{v[2]}",
            path=git_exe,
            details=f"Git version {v[0]}.{v[1]}.{v[2]} is below minimum 2.40.",
            remediation="Upgrade Git to 2.40+.",
        )

    return CheckResult(
        name="git",
        category="vcs",
        required=True,
        status="PASS",
        version=f"{v[0]}.{v[1]}.{v[2]}",
        path=git_exe,
        details=out,
    )


def check_git_identity(repo_root: Path) -> CheckResult:
    git_exe = shutil.which("git") or "git"
    rc1, user_name, _ = _run_cmd([git_exe, "-C", str(repo_root), "config", "user.name"])
    rc2, user_email, _ = _run_cmd([git_exe, "-C", str(repo_root), "config", "user.email"])

    if rc1 != 0 or not user_name or rc2 != 0 or not user_email:
        return CheckResult(
            name="git_identity",
            category="identity",
            required=True,
            status="FAIL",
            details=f"Git user name/email not configured (name={user_name!r}, email={user_email!r})",
            remediation='Run: git config --global user.name "Your Name" && git config --global user.email "you@example.com"',
        )

    # Check user memory folder
    # Normalize github login id
    match = re.search(r"\+([a-zA-Z0-9_-]+)@", user_email)
    login_candidate = match.group(1).lower() if match else user_name.lower().replace(" ", "-")

    mem_dir = repo_root / "ai-tooling" / "memory" / "user" / login_candidate
    mem_exists = mem_dir.is_dir()

    details_str = f"Author: {user_name} <{user_email}> (user memory: {mem_dir.name}{' [present]' if mem_exists else ' [not yet created]'})"

    return CheckResult(
        name="git_identity",
        category="identity",
        required=True,
        status="PASS",
        details=details_str,
    )


def check_uv() -> CheckResult:
    uv_exe = shutil.which("uv")
    if not uv_exe:
        # Check standard user local bin
        user_local = Path.home() / ".local" / "bin" / ("uv.exe" if sys.platform == "win32" else "uv")
        if user_local.is_file():
            uv_exe = str(user_local)

    if not uv_exe:
        return CheckResult(
            name="uv",
            category="tooling",
            required=True,
            status="FAIL",
            details="Astral uv executable not found on PATH.",
            remediation='Windows: powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"\nPOSIX: curl -LsSf https://astral.sh/uv/install.sh | sh',
        )

    rc, out, _ = _run_cmd([uv_exe, "--version"])
    v = _parse_semver(out)
    if rc != 0 or not v:
        return CheckResult(
            name="uv",
            category="tooling",
            required=True,
            status="FAIL",
            path=uv_exe,
            details=f"Failed to query uv version: {out}",
            remediation="Reinstall Astral uv.",
        )

    return CheckResult(
        name="uv",
        category="tooling",
        required=True,
        status="PASS",
        version=f"{v[0]}.{v[1]}.{v[2]}",
        path=uv_exe,
        details=out,
    )


def check_headroom() -> CheckResult:
    headroom_exe = shutil.which("headroom")
    if not headroom_exe:
        user_local = Path.home() / ".local" / "bin" / ("headroom.exe" if sys.platform == "win32" else "headroom")
        if user_local.is_file():
            headroom_exe = str(user_local)

    if not headroom_exe:
        return CheckResult(
            name="headroom",
            category="cost_layers",
            required=True,
            status="FAIL",
            details="Headroom CLI executable not found.",
            remediation='Install via uv: uv tool install --python 3.13 "headroom-ai[proxy,mcp]"',
        )

    rc, out, _ = _run_cmd([headroom_exe, "--version"])
    v = _parse_semver(out)
    if rc != 0 or not v:
        return CheckResult(
            name="headroom",
            category="cost_layers",
            required=True,
            status="FAIL",
            path=headroom_exe,
            details=f"Failed to query headroom version (code {rc}): {out}",
            remediation='Install via uv: uv tool install --python 3.13 "headroom-ai[proxy,mcp]"',
        )
    if v < (0, 35, 0):
        return CheckResult(
            name="headroom",
            category="cost_layers",
            required=True,
            status="FAIL",
            version=f"{v[0]}.{v[1]}.{v[2]}",
            path=headroom_exe,
            details=f"Headroom version {v[0]}.{v[1]}.{v[2]} is below required min 0.35.0",
            remediation='Upgrade via uv: uv tool install --upgrade --python 3.13 "headroom-ai[proxy,mcp]"',
        )

    version_str = f"{v[0]}.{v[1]}.{v[2]}"
    return CheckResult(
        name="headroom",
        category="cost_layers",
        required=True,
        status="PASS",
        version=version_str,
        path=headroom_exe,
        details=f"Headroom CLI {version_str}",
    )


def check_ast_grep() -> CheckResult:
    sg_exe = shutil.which("ast-grep")
    if not sg_exe:
        exe_dir = Path(sys.executable).parent
        bin_name = "ast-grep.exe" if sys.platform == "win32" else "ast-grep"
        candidates = [
            exe_dir / ("Scripts" if sys.platform == "win32" else "bin") / bin_name,
        ]
        user_scheme = "nt_user" if sys.platform == "win32" else "posix_user"
        user_scripts = sysconfig.get_path("scripts", scheme=user_scheme)
        if user_scripts:
            candidates.append(Path(user_scripts) / bin_name)
        for cand in candidates:
            if cand.is_file():
                sg_exe = str(cand)
                break

    if not sg_exe:
        return CheckResult(
            name="ast-grep",
            category="cost_layers",
            required=True,
            status="FAIL",
            details="ast-grep CLI not found.",
            remediation="Install via: pip install ast-grep-cli (or npm install -g @ast-grep/cli)",
        )

    rc, out, _ = _run_cmd([sg_exe, "--version"])
    v = _parse_semver(out)
    if rc != 0 or not v:
        return CheckResult(
            name="ast-grep",
            category="cost_layers",
            required=True,
            status="FAIL",
            path=sg_exe,
            details=f"Failed to query ast-grep version (code {rc}): {out}",
            remediation="Install via: pip install ast-grep-cli (or npm install -g @ast-grep/cli)",
        )
    if v < (0, 40, 0):
        return CheckResult(
            name="ast-grep",
            category="cost_layers",
            required=True,
            status="FAIL",
            version=f"{v[0]}.{v[1]}.{v[2]}",
            path=sg_exe,
            details=f"ast-grep version {v[0]}.{v[1]}.{v[2]} is below required min 0.40.0",
            remediation="Upgrade via: pip install --upgrade ast-grep-cli",
        )

    version_str = f"{v[0]}.{v[1]}.{v[2]}"
    return CheckResult(
        name="ast-grep",
        category="cost_layers",
        required=True,
        status="PASS",
        version=version_str,
        path=sg_exe,
        details=f"ast-grep {version_str}",
    )


def check_qmd(repo_root: Path) -> CheckResult:
    qmd_exe = shutil.which("qmd.cmd") if sys.platform == "win32" else shutil.which("qmd")
    if not qmd_exe:
        qmd_exe = shutil.which("qmd.exe") or shutil.which("qmd")

    if not qmd_exe:
        return CheckResult(
            name="qmd",
            category="cost_layers",
            required=True,
            status="FAIL",
            details="qmd CLI not found on PATH.",
            remediation="Install via: npm install -g @tobilu/qmd",
        )

    rc, out, _ = _run_cmd([qmd_exe, "--version"])
    v = _parse_semver(out)
    if rc != 0 or not v:
        return CheckResult(
            name="qmd",
            category="cost_layers",
            required=True,
            status="FAIL",
            path=qmd_exe,
            details=f"Failed to query qmd version (code {rc}): {out}",
            remediation="Reinstall qmd via: npm install -g @tobilu/qmd",
        )
    version_str = f"{v[0]}.{v[1]}.{v[2]}"

    # Check SQLite index across standard candidates
    user_home = Path.home()
    local_app_data = os.environ.get("LOCALAPPDATA") or str(user_home / "AppData" / "Local")
    xdg_cache = os.environ.get("XDG_CACHE_HOME") or str(user_home / ".cache")
    db_candidates = [repo_root / ".qmd" / "index.sqlite"]
    if (
        repo_root.parent.name == "worktrees"
        and repo_root.parent.parent.name == "scratch"
        and len(repo_root.parents) >= 3
    ):
        db_candidates.append(repo_root.parents[2] / ".qmd" / "index.sqlite")
    db_candidates.extend(
        [
            Path(xdg_cache) / "qmd" / "index.sqlite",
            user_home / ".cache" / "qmd" / "index.sqlite",
            Path(local_app_data) / "qmd" / "index.sqlite",
        ]
    )
    db_path = None
    for cand in db_candidates:
        if cand.is_file():
            db_path = cand
            break

    db_healthy = db_path is not None and db_path.stat().st_size > 0
    db_name = db_path.name if db_path else "index.sqlite"
    details = f"qmd {version_str}; index: {db_name} ({'healthy, ' + str(db_path.stat().st_size // 1024) + ' KB' if db_healthy else 'missing/empty'})"

    return CheckResult(
        name="qmd",
        category="cost_layers",
        required=True,
        status="PASS" if db_healthy else "WARN",
        version=version_str,
        path=qmd_exe,
        details=details,
        remediation="Run: python scripts/qmd/qmd_preflight.py (or setup collections after user approval)" if not db_healthy else None,
    )


def check_gh() -> CheckResult:
    gh_exe = shutil.which("gh")
    if not gh_exe:
        return CheckResult(
            name="gh",
            category="auth",
            required=False,
            status="WARN",
            details="GitHub CLI (gh) not found on PATH.",
            remediation="Install GitHub CLI from https://cli.github.com/.",
        )

    rc, out, _ = _run_cmd([gh_exe, "auth", "status"])
    is_auth = (rc == 0) and ("Logged in to" in out or "Logged in to" in _)

    return CheckResult(
        name="gh",
        category="auth",
        required=False,
        status="PASS" if is_auth else "WARN",
        path=gh_exe,
        details="GitHub CLI authenticated" if is_auth else "GitHub CLI installed but not authenticated (run: gh auth login)",
        remediation="Run: gh auth login" if not is_auth else None,
    )


def _pkg_version(module: Any, dist_name: str) -> str:
    ver = getattr(module, "__version__", None)
    if isinstance(ver, str) and ver.strip():
        return ver.strip()
    try:
        return importlib.metadata.version(dist_name)
    except importlib.metadata.PackageNotFoundError:
        return "installed"
def _check_python_package(
    name: str,
    import_name: str,
    dist_name: str,
    *,
    required: bool,
    missing_details: str,
    remediation: str,
    available_details: str | None = None,
) -> CheckResult:
    try:
        mod = importlib.import_module(import_name)
        v = _pkg_version(mod, dist_name)
        return CheckResult(
            name,
            "python_deps",
            required,
            "PASS",
            version=v,
            details=available_details or f"{dist_name} available",
        )
    except ImportError:
        return CheckResult(
            name,
            "python_deps",
            required,
            "FAIL" if required else "WARN",
            details=missing_details,
            remediation=remediation,
        )


def check_python_dependencies() -> list[CheckResult]:
    results = [
        _check_python_package(
            "pyyaml",
            "yaml",
            "PyYAML",
            required=True,
            missing_details="PyYAML missing",
            remediation="pip install pyyaml",
        ),
        _check_python_package(
            "pytest",
            "pytest",
            "pytest",
            required=True,
            missing_details="pytest missing (required by CI and test suite)",
            remediation="pip install pytest",
        ),
        _check_python_package(
            "requests",
            "requests",
            "requests",
            required=True,
            missing_details="requests missing (required by CI and HTTP helpers)",
            remediation="pip install requests",
        ),
        _check_python_package(
            "cryptography",
            "cryptography",
            "cryptography",
            required=False,
            missing_details="Cryptography missing (encrypted vault uses OS keyring fallback)",
            remediation="pip install cryptography",
            available_details="Cryptography available (encrypted vault enabled)",
        ),
        _check_python_package(
            "rich",
            "rich",
            "rich",
            required=False,
            missing_details="Rich missing (TUI uses plain text)",
            remediation="pip install rich",
            available_details="Rich TUI available",
        ),
        _check_python_package(
            "prompt_toolkit",
            "prompt_toolkit",
            "prompt_toolkit",
            required=False,
            missing_details="prompt_toolkit missing (chat TUI uses plain text)",
            remediation="pip install prompt_toolkit",
            available_details="prompt_toolkit TUI input available",
        ),
    ]

    # Web distillation stack (optional research dependency)
    web_deps = ["trafilatura", "readability", "markdownify", "httpx"]
    pypi_map = {"readability": "readability-lxml"}
    missing_web = []
    for dep in web_deps:
        try:
            __import__(dep)
        except ImportError:
            missing_web.append(dep)

    if missing_web:
        pip_args = " ".join(pypi_map.get(m, m) for m in missing_web)
        results.append(
            CheckResult(
                "web_distillation",
                "python_deps",
                False,
                "WARN",
                details=f"Missing web distillation libraries: {', '.join(missing_web)}",
                remediation=f"pip install {pip_args}",
            )
        )
    else:
        try:
            __import__("h2")
            h2_note = "HTTP/2 enabled via h2"
        except ImportError:
            h2_note = "HTTP/1.1; optional httpx[http2] not installed"
        results.append(
            CheckResult(
                "web_distillation",
                "python_deps",
                False,
                "PASS",
                details=f"Web distillation stack available ({h2_note})",
            )
        )

    return results


def _probe_cli_extension(
    name: str,
    executables: tuple[str, ...],
    version_args: list[str],
    *,
    label: str,
    missing_details: str,
    remediation: str | None = None,
) -> CheckResult:
    exe_path: str | None = None
    for candidate in executables:
        exe_path = shutil.which(candidate)
        if exe_path:
            break

    if not exe_path:
        return CheckResult(
            name=name,
            category="extensions",
            required=False,
            status="WARN",
            details=missing_details,
            remediation=remediation,
        )

    version_str: str | None = None
    if version_args and not exe_path.lower().endswith(".ps1"):
        rc, out, err = _run_cmd([exe_path, *version_args], timeout=3.0)
        if rc != 0:
            err_msg = (err or out).strip().splitlines()[0][:120] if (err or out).strip() else "unknown error"
            return CheckResult(
                name=name,
                category="extensions",
                required=False,
                status="WARN",
                path=exe_path,
                details=f"{label} probe failed (exit {rc}): {err_msg}",
                remediation=remediation,
            )
        v = _parse_semver(out or err)
        if v:
            version_str = f"{v[0]}.{v[1]}.{v[2]}"

    details = f"{label} {version_str}".strip() if version_str else f"{label} available ({Path(exe_path).name})"
    return CheckResult(
        name=name,
        category="extensions",
        required=False,
        status="PASS",
        version=version_str,
        path=exe_path,
        details=details,
    )


def check_harness_cli(repo_root: Path) -> CheckResult:
    candidates = ("harness.exe", "harness") if sys.platform == "win32" else ("harness",)
    harness_exe: str | None = None
    for cand in candidates:
        found = shutil.which(cand)
        if found:
            harness_exe = found
            break

    if harness_exe:
        try:
            same_as_repo = Path(harness_exe).resolve().parent == repo_root.resolve()
        except OSError:
            same_as_repo = False
        if not same_as_repo and not harness_exe.lower().endswith(".ps1"):
            rc, out, err = _run_cmd([harness_exe, "--version"], timeout=3.0)
            if rc != 0:
                err_msg = (err or out).strip().splitlines()[0][:120] if (err or out).strip() else "unknown error"
                return CheckResult(
                    name="harness_cli",
                    category="extensions",
                    required=False,
                    status="WARN",
                    path=harness_exe,
                    details=f"Harness CLI probe failed (exit {rc}): {err_msg}",
                    remediation="Run via: python scripts/cli/harness.py --help",
                )
            v = _parse_semver(out or err)
            version_str = f"{v[0]}.{v[1]}.{v[2]}" if v else None
            return CheckResult(
                name="harness_cli",
                category="extensions",
                required=False,
                status="PASS",
                version=version_str,
                path=harness_exe,
                details=f"Harness CLI {version_str}" if version_str else f"Harness CLI available ({Path(harness_exe).name})",
            )

    for wrapper_name in ("harness.cmd", "harness.ps1", "harness.sh"):
        wrapper = repo_root / wrapper_name
        if wrapper.is_file():
            return CheckResult(
                name="harness_cli",
                category="extensions",
                required=False,
                status="PASS",
                path=str(wrapper),
                details=f"Repo harness wrapper available ({wrapper_name}; Python fallback)",
            )

    return CheckResult(
        name="harness_cli",
        category="extensions",
        required=False,
        status="WARN",
        details="Harness CLI binary/wrapper not found",
        remediation="Run via: python scripts/cli/harness.py --help",
    )


def check_headless_browser() -> CheckResult:
    env_candidates = [
        os.environ.get("CHROME_BIN"),
        os.environ.get("CHROME_PATH"),
        os.environ.get("EDGE_BIN"),
        os.environ.get("EDGE_PATH"),
    ]
    which_candidates = [
        shutil.which("chrome"),
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("msedge"),
    ]
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    os_candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.join(local_app_data, r"Google\Chrome\Application\chrome.exe") if local_app_data else None,
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        os.path.join(local_app_data, r"Microsoft\Edge\Application\msedge.exe") if local_app_data else None,
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/microsoft-edge",
    ]
    for cand in [*env_candidates, *which_candidates, *os_candidates]:
        if cand and os.path.isfile(cand):
            return CheckResult(
                name="headless_browser",
                category="extensions",
                required=False,
                status="PASS",
                path=cand,
                details=f"Headless browser available ({Path(cand).name})",
            )

    return CheckResult(
        name="headless_browser",
        category="extensions",
        required=False,
        status="WARN",
        details="Chrome/Edge browser not found (optional; needed for web CDP capture)",
    )


def check_docker_noir() -> CheckResult:
    docker_exe = shutil.which("docker")
    noir_exe = shutil.which("noir")
    working_parts: list[str] = []
    failed_parts: list[str] = []
    version_str: str | None = None

    for tool_name, tool_exe in (("noir", noir_exe), ("docker", docker_exe)):
        if not tool_exe:
            continue
        rc, out, err = _run_cmd([tool_exe, "--version"], timeout=3.0)
        if rc != 0:
            failed_parts.append(f"{tool_name} (exit {rc})")
            continue
        v = _parse_semver(out or err)
        if v:
            ver = f"{v[0]}.{v[1]}.{v[2]}"
            version_str = version_str or ver
            working_parts.append(f"{tool_name} {ver}")
        else:
            working_parts.append(tool_name)

    if working_parts:
        suffix = f"; probe failed: {', '.join(failed_parts)}" if failed_parts else ""
        return CheckResult(
            name="docker_noir",
            category="extensions",
            required=False,
            status="PASS",
            version=version_str,
            path=noir_exe or docker_exe,
            details=f"Found: {', '.join(working_parts)}{suffix}",
        )

    if failed_parts:
        return CheckResult(
            name="docker_noir",
            category="extensions",
            required=False,
            status="WARN",
            path=noir_exe or docker_exe,
            details=f"Docker/Noir probe failed: {', '.join(failed_parts)}",
        )

    return CheckResult(
        name="docker_noir",
        category="extensions",
        required=False,
        status="WARN",
        details="Neither Docker nor Noir CLI found (optional attack-surface scanner)",
    )


def check_core_harness_wiki(repo_root: Path) -> CheckResult:
    candidates: list[Path] = []
    env_source = os.environ.get("CORE_HARNESS_WIKI_SOURCE")
    if env_source:
        candidates.append(Path(env_source))
    candidates.append(repo_root.parent / "core-harness-wiki")
    if (
        repo_root.parent.name == "worktrees"
        and repo_root.parent.parent.name == "scratch"
        and len(repo_root.parents) >= 3
    ):
        candidates.append(repo_root.parents[2].parent / "core-harness-wiki")

    for cand in candidates:
        if cand.is_dir() and (cand / "docs").is_dir():
            return CheckResult(
                name="core_harness_wiki",
                category="extensions",
                required=False,
                status="PASS",
                path=str(cand),
                details=f"Core Harness Wiki source available ({cand.name})",
            )

    return CheckResult(
        name="core_harness_wiki",
        category="extensions",
        required=False,
        status="WARN",
        details="Sibling core-harness-wiki not found (optional; set CORE_HARNESS_WIKI_SOURCE)",
        remediation="Clone Koality-Assured/core-harness-wiki as ../core-harness-wiki or set CORE_HARNESS_WIKI_SOURCE",
    )


def check_optional_extensions(repo_root: Path | None = None) -> list[CheckResult]:
    root = repo_root or REPO_ROOT
    mmdc_exes = ("mmdc.cmd", "mmdc") if sys.platform == "win32" else ("mmdc",)

    results = [
        check_harness_cli(root),
        _probe_cli_extension(
            "cloudflare_cli",
            ("cf", "wrangler"),
            [],
            label="Cloudflare CLI",
            missing_details="Cloudflare CLI not found",
            remediation="npm install -g cf wrangler",
        ),
        _probe_cli_extension(
            "local_ai",
            ("ollama",),
            ["--version"],
            label="Ollama CLI",
            missing_details="Local AI runtime (ollama) not found (optional)",
        ),
        _probe_cli_extension(
            "terraform",
            ("terraform", "tofu"),
            ["version"],
            label="Terraform / OpenTofu",
            missing_details="Terraform / OpenTofu not found (optional IaC)",
        ),
        _probe_cli_extension(
            "bifrost",
            ("bifrost",),
            ["--version"],
            label="Bifrost CLI",
            missing_details="Maxim Bifrost CLI not found (optional AI gateway)",
            remediation="npx @maximhq/bifrost install",
        ),
        _probe_cli_extension(
            "mmdc",
            mmdc_exes,
            ["--version"],
            label="Mermaid CLI",
            missing_details="Mermaid CLI (mmdc) not found (optional offline renderer)",
            remediation="npm install -g @mermaid-js/mermaid-cli",
        ),
        _probe_cli_extension(
            "ffmpeg",
            ("ffmpeg",),
            ["-version"],
            label="ffmpeg",
            missing_details="ffmpeg not found (optional; needed for video/GIF capture)",
        ),
        check_headless_browser(),
        check_docker_noir(),
        check_core_harness_wiki(root),
    ]
    return results


# --- Orchestrator ---


def run_workstation_verification(
    repo_root: Path,
    include_optional: bool = False,
) -> tuple[bool, list[CheckResult]]:
    checks: list[CheckResult] = []

    checks.append(check_cpython())
    checks.append(check_node())
    checks.append(check_git())
    checks.append(check_git_identity(repo_root))
    checks.append(check_uv())
    checks.append(check_headroom())
    checks.append(check_ast_grep())
    checks.append(check_qmd(repo_root))
    checks.append(check_gh())
    checks.extend(check_python_dependencies())

    if include_optional:
        checks.extend(check_optional_extensions(repo_root))

    all_passed = all(c.status != "FAIL" for c in checks if c.required)
    return all_passed, checks


def build_remediation_summary(checks: list[CheckResult]) -> list[str]:
    remediations = []
    for c in checks:
        if c.status in ("FAIL", "WARN") and c.remediation:
            remediations.append(f"[{c.name}] {c.remediation}")
    return remediations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output")
    parser.add_argument("--strict", action="store_true", help="Fail if any warning exists")
    parser.add_argument("--fix", action="store_true", help="Display copy-paste remediation commands")
    parser.add_argument(
        "--include-optional",
        action="store_true",
        help="Probe optional extensions (Harness CLI, Cloudflare, Ollama, Terraform, Bifrost, Mermaid, Media capture, Docker/Noir, Core Wiki)",
    )
    args = parser.parse_args(argv)

    repo_root = REPO_ROOT
    all_passed, checks = run_workstation_verification(repo_root, include_optional=args.include_optional)

    if args.strict:
        has_warnings = any(c.status == "WARN" for c in checks)
        success = all_passed and not has_warnings
    else:
        success = all_passed

    req_passed = sum(1 for c in checks if c.required and c.status == "PASS")
    req_failed = sum(1 for c in checks if c.required and c.status == "FAIL")
    warn_count = sum(1 for c in checks if c.status == "WARN")

    if args.json:
        payload = {
            "status": "PASS" if success else "FAIL",
            "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "summary": {
                "required_passed": req_passed,
                "required_failed": req_failed,
                "warnings": warn_count,
                "total_checks": len(checks),
            },
            "checks": [c.to_dict() for c in checks],
            "remediations": build_remediation_summary(checks),
        }
        print(json.dumps(payload, indent=2))
        return 0 if success else 1

    print("\n=== Workstation Onboarding & Prerequisite Verification ===")
    for c in checks:
        if c.status == "PASS":
            tag = "\033[92mPASS\033[0m" if sys.stdout.isatty() else "PASS"
        elif c.status == "WARN":
            tag = "\033[93mWARN\033[0m" if sys.stdout.isatty() else "WARN"
        else:
            tag = "\033[91mFAIL\033[0m" if sys.stdout.isatty() else "FAIL"

        req_label = "(required)" if c.required else "(optional)"
        print(f"  [{tag}] {c.name:<18} {req_label:<11} {c.details or ''}")

    print("\n------------------------------------------------------------")
    print(f"Summary: {req_passed} required passed, {req_failed} failed, {warn_count} warnings")

    if args.fix or not success:
        rems = build_remediation_summary(checks)
        if rems:
            print("\nSuggested Remediations:")
            for r in rems:
                print(f"  - {r}")

    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
