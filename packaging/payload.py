"""Stage identical build identity and skill files for wheels and frozen executables.

Only stdlib imports: Hatch's isolated build must not import the rendering stack.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tomllib
from pathlib import Path


def stage_payload(root: Path, target: Path) -> Path:
    target.mkdir(parents=True, exist_ok=True)
    try:
        if not (root / ".git").exists():
            raise FileNotFoundError("not a source checkout")
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            text=True,
            timeout=5,
            stderr=subprocess.DEVNULL,
        ).strip()
        dirty = subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=root,
            text=True,
            timeout=5,
            stderr=subprocess.DEVNULL,
        ).strip()
        commit += "-dirty" if dirty else ""
    except (OSError, subprocess.SubprocessError):
        # A source distribution retains the identity captured when it was built.
        saved = root / "build-identity.json"
        commit = (
            json.loads(saved.read_text(encoding="utf-8")).get("commit") if saved.exists() else None
        )
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    version = project["version"]
    # Only the tagged release lane stamps ``release``; every other wheel or freeze is ``dev``.
    channel = os.environ.get("ARCAVEX_BUILD_CHANNEL", "dev")
    if channel not in {"release", "dev"}:
        raise SystemExit(f"ARCAVEX_BUILD_CHANNEL must be 'release' or 'dev', not {channel!r}")
    (target / "build.json").write_text(
        json.dumps({"version": version, "commit": commit, "channel": channel}, indent=2) + "\n",
        encoding="utf-8",
    )
    skill = target / "skill"
    shutil.copytree(root / "skills" / "arcavex-design-studio", skill, dirs_exist_ok=True)
    marker = skill / "SKILL.md"
    marker.write_text(
        marker.read_text(encoding="utf-8").replace(
            "<!-- engine-build -->",
            f"Engine build: `{version} (commit {commit or 'unknown'}, channel {channel})`.",
        ),
        encoding="utf-8",
        newline="\n",
    )
    # The companion skills carry no build marker: they drive whichever engine is installed.
    for companion in ("arcavex-workspace",):
        source = root / "skills" / companion
        if source.is_dir():
            shutil.copytree(
                source,
                target / "skills" / companion,
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("__pycache__"),
            )
    return target
