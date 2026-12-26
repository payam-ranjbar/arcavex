"""Install the bundled design skill into an AI harness's skill directory.

The engine ships a skill that teaches an agent how to use it: the authoring loop, how to establish
an art direction, how to treat each aspect ratio, and how to build an effect the built-ins do not
provide. Discoverability is the whole point — the capability already exists, and an agent that does
not know it exists will not reach for it.

Targets are a small preset table plus an explicit path. Only the layout of the *destination* varies;
the skill content is identical everywhere.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from arcavex.build_info import engine_label
from arcavex.kernel.api import SkillInstallReport, SkillTargetInfo
from arcavex.kernel.diagnostics import Diagnostic, diagnostic

SKILL_NAME = "arcavex-design-studio"
#: Skills installed beside the design skill. ``arcavex-workspace`` creates and finds the folders
#: that hold one organization's or project's brand, templates and jobs.
COMPANION_SKILLS = ("arcavex-workspace",)


@dataclass(frozen=True)
class _Target:
    key: str
    label: str
    #: Directory relative to the user's home (personal) or the working directory (project).
    relative: str
    verified: bool
    aliases: tuple[str, ...] = ()


# The Agent Skills standard fixes the SKILL.md *format*, not where a host looks for it, so each
# tool needs its own destination. Both paths below are from the vendors' own documentation:
# Claude Code reads `.claude/skills`, and Codex and the ChatGPT desktop app both implement the
# open standard at `.agents/skills` — they are one destination, not two.
_TARGETS: tuple[_Target, ...] = (
    _Target("claude-code", "Claude Code", ".claude/skills", True),
    _Target(
        "agents",
        "Codex / ChatGPT (Agent Skills standard)",
        ".agents/skills",
        True,
        aliases=("codex", "chatgpt"),
    ),
)

_TARGETS_BY_KEY = {
    key: target for target in _TARGETS for key in (target.key, *target.aliases)
}


def bundled_skill_dir() -> Path | None:
    """Locate the skill shipped with this installation, or ``None`` if it is absent.

    Two layouts: ``arcavex/_bundled/skill`` inside an installed wheel (created by the build's
    force-include), and ``skills/<name>`` in a source checkout.
    """
    packaged = Path(__file__).resolve().parents[1] / "_bundled" / "skill"
    if (packaged / "SKILL.md").is_file():
        return packaged
    source = Path(__file__).resolve().parents[3] / "skills" / SKILL_NAME
    if (source / "SKILL.md").is_file():
        return source
    return None


def companion_skill_dirs() -> list[Path]:
    """Locate the skills shipped beside the design skill; absent ones are left out."""
    here = Path(__file__).resolve()
    out: list[Path] = []
    for name in COMPANION_SKILLS:
        for root in (here.parents[1] / "_bundled" / "skills", here.parents[3] / "skills"):
            if (root / name / "SKILL.md").is_file():
                out.append(root / name)
                break
    return out


def target_infos(
    explicit: Path | None = None, *, project: bool = False
) -> list[SkillTargetInfo]:
    """Describe every install destination and whether the skill is already present.

    ``project`` resolves the same layouts against the working directory instead of the home
    directory, so a campaign repository can carry the skill for whoever clones it.
    """
    if explicit is not None:
        destination = Path(explicit).expanduser().resolve() / SKILL_NAME
        return [
            SkillTargetInfo(
                key="path",
                label="Explicit path",
                path=str(destination),
                installed=(destination / "SKILL.md").is_file(),
                verified=True,
            )
        ]
    out: list[SkillTargetInfo] = []
    for target in _TARGETS:
        # The user's real home, not ARCAVEX_HOME: a harness reads its skills from its own config
        # directory, which is independent of where the engine keeps fonts and extensions.
        base = Path.cwd() if project else Path.home()
        destination = base / target.relative / SKILL_NAME
        out.append(
            SkillTargetInfo(
                key=target.key,
                label=target.label,
                path=str(destination),
                installed=(destination / "SKILL.md").is_file(),
                verified=target.verified,
            )
        )
    return out


class SkillService:
    """Copies the bundled skills into one or more harness skill directories."""

    def list_targets(
        self, path: Path | None = None, *, project: bool = False
    ) -> SkillInstallReport:
        """Report every destination without writing anything."""
        source = bundled_skill_dir()
        if source is None:
            return _missing_skill()
        return SkillInstallReport(
            ok=True,
            skill=SKILL_NAME,
            source=str(source),
            targets=target_infos(path, project=project),
            installed=[],
            companions=[skill.name for skill in companion_skill_dirs()],
        )

    def install(
        self,
        *,
        targets: list[str] | None = None,
        path: Path | None = None,
        force: bool = False,
        project: bool = False,
    ) -> SkillInstallReport:
        """Copy the skill to each requested target; never raises.

        With neither ``targets`` nor ``path``, installs to every preset destination — the common
        case is a user who wants their assistants to know about the engine, not one in particular.
        """
        source = bundled_skill_dir()
        if source is None:
            return _missing_skill()

        if path is not None:
            wanted = target_infos(path)
        else:
            keys = targets or [t.key for t in _TARGETS]
            unknown = [k for k in keys if k not in _TARGETS_BY_KEY]
            if unknown:
                known = ", ".join(sorted(_TARGETS_BY_KEY))
                return SkillInstallReport(
                    ok=False,
                    skill=SKILL_NAME,
                    source=str(source),
                    targets=[],
                    installed=[],
                    diagnostics=[
                        diagnostic(
                            "ARC-SKL-001",
                            f"Unknown skill target {unknown[0]!r}",
                            hint=f"Use one of: {known}; or --path DIR for any other location.",
                        )
                    ],
                )
            resolved = {_TARGETS_BY_KEY[k].key for k in keys}
            wanted = [t for t in target_infos(project=project) if t.key in resolved]

        installed: list[str] = []
        diagnostics: list[Diagnostic] = []
        companions = companion_skill_dirs()
        copies = [
            (skill, Path(target.path).with_name(skill.name) if skill != source
             else Path(target.path))
            for target in wanted
            for skill in (source, *companions)
        ]
        for skill, destination in copies:
            if destination.exists() and not force:
                if (destination / "SKILL.md").is_file():
                    diagnostics.append(
                        diagnostic(
                            "ARC-SKL-003",
                            f"Skill already installed at {destination}",
                            severity="warning",
                            hint="Pass --force to overwrite it with this build's version.",
                        )
                    )
                    continue
            try:
                if destination.exists():
                    shutil.rmtree(destination)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(
                    skill, destination, ignore=shutil.ignore_patterns("__pycache__")
                )
                marker = destination / "SKILL.md"
                marker.write_text(
                    marker.read_text(encoding="utf-8").replace(
                        "<!-- engine-build -->", f"Engine build: `{engine_label()}`."
                    ), encoding="utf-8", newline="\n",
                )
                installed.append(str(destination))
            except OSError as exc:
                diagnostics.append(
                    diagnostic(
                        "ARC-SKL-002",
                        f"Could not write the skill to {destination}: {exc.strerror or exc}",
                        hint="Check the directory is writable, or pass --path to choose another.",
                    )
                )

        return SkillInstallReport(
            ok=bool(installed) or not diagnostics,
            skill=SKILL_NAME,
            source=str(source),
            targets=wanted,
            installed=installed,
            companions=[skill.name for skill in companions],
            diagnostics=diagnostics,
        )


def _missing_skill() -> SkillInstallReport:
    return SkillInstallReport(
        ok=False,
        skill=SKILL_NAME,
        source="",
        targets=[],
        installed=[],
        diagnostics=[
            diagnostic(
                "ARC-SKL-004",
                "This installation ships no bundled skill",
                hint=(
                    "Reinstall from a wheel built with the skill included, or run from a source "
                    "checkout where skills/ is present."
                ),
            )
        ],
    )
