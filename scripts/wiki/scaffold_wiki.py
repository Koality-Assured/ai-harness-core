"""Scaffold and synchronize the zero-dependency Core Harness Wiki engine into a repository.

tags: [wiki, harness, github-pages, documentation, deploy]
routing_hints: [wiki, core-harness-wiki, github-pages, scaffold-wiki, manifest]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

_LIB = Path(__file__).resolve().parents[1] / "_lib"
if str(_LIB) not in sys.path:
    sys.path.insert(0, str(_LIB))


def _default_wiki_source() -> Optional[Path]:
    """Resolve a portable local source without embedding a workstation path."""
    configured = os.environ.get("CORE_HARNESS_WIKI_SOURCE")
    if configured:
        return Path(configured)

    sibling = Path(__file__).resolve().parents[3] / "core-harness-wiki"
    return sibling if sibling.exists() else None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scaffold or synchronize the zero-dependency Core Harness Wiki engine."
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=Path("."),
        help="Target repository directory (defaults to current directory).",
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=_default_wiki_source(),
        help=(
            "Source directory containing the canonical core-harness-wiki files "
            "(or set CORE_HARNESS_WIKI_SOURCE)."
        ),
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Run validation scripts in target repository without copying files.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    target_root = args.target.resolve()
    source_root = args.source.resolve() if args.source else None

    print(f"[*] Core Harness Wiki Scaffolder")
    print(f"    Target: {target_root}")
    print(f"    Source: {source_root or '<not configured>'}")

    if args.validate_only:
        validate_script = target_root / "docs" / "scripts" / "validate-content.mjs"
        if not validate_script.exists():
            print(f"[!] Validation script not found at {validate_script}")
            return 1
        res = subprocess.run(["node", str(validate_script)], cwd=str(target_root))
        return res.returncode

    if source_root is None:
        print(
            "[!] No canonical wiki source configured. Pass --source <path> "
            "or set CORE_HARNESS_WIKI_SOURCE."
        )
        return 2

    if not source_root.exists():
        print(f"[!] Canonical wiki source directory not found: {source_root}")
        return 1

    # 1. Ensure docs/ exists in target
    target_docs = target_root / "docs"
    source_docs = source_root / "docs"

    files_to_copy = [
        "index.html",
        "styles.css",
        "app.jsx",
        "shell.jsx",
        "home.jsx",
        "article.jsx",
        "other-screens.jsx",
        "tweaks-panel.jsx",
        "loader.js",
        "markdown.js",
        "data.js",
        "favicon.svg",
        ".nojekyll",
    ]

    print("[*] Copying core web application assets into docs/...")
    target_docs.mkdir(parents=True, exist_ok=True)
    for fname in files_to_copy:
        src = source_docs / fname
        dest = target_docs / fname
        if src.exists():
            shutil.copy2(src, dest)

    # 2. Copy build scripts
    target_scripts = target_docs / "scripts"
    source_scripts = source_docs / "scripts"
    target_scripts.mkdir(parents=True, exist_ok=True)
    for sname in ["lib.mjs", "build-manifest.mjs", "validate-content.mjs", "sync-site-content.mjs", "dashboard-stats.mjs"]:
        src = source_scripts / sname
        dest = target_scripts / sname
        if src.exists():
            shutil.copy2(src, dest)

    # 3. Create default wiki.config.json if not present
    target_config = target_root / "wiki.config.json"
    if not target_config.exists():
        print("[*] Generating default wiki.config.json...")
        default_config: Dict[str, Any] = {
            "name": f"{target_root.name.replace('-', ' ').title()} Wiki",
            "tagline": "Repository Documentation & Knowledge Portal",
            "description": f"Documentation and architectural guidance for {target_root.name}.",
            "org": "Koality-Assured",
            "repo": f"Koality-Assured/{target_root.name}",
            "branch": "main",
            "defaultTheme": "operative",
        }
        target_config.write_text(json.dumps(default_config, indent=2) + "\n", encoding="utf-8")

    # 4. Run build-manifest
    build_script = target_scripts / "build-manifest.mjs"
    if build_script.exists():
        print("[*] Building initial manifest...")
        subprocess.run(["node", str(build_script)], cwd=str(target_root))

    print("[+] Core Harness Wiki setup complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
