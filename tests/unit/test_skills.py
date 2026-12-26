"""Bundled-skill installation."""

from __future__ import annotations

from pathlib import Path

import pytest

from arcavex.bootstrap import build_facade
from arcavex.services.skills import SKILL_NAME, SkillService, bundled_skill_dir


def test_repo_ships_the_skill() -> None:
    """A source checkout resolves the skill, so `skill install` works before any wheel build."""
    source = bundled_skill_dir()
    assert source is not None
    assert (source / "SKILL.md").is_file()
    assert (source / "references").is_dir()


def test_skill_frontmatter_is_present() -> None:
    """Harnesses key on the YAML frontmatter; without it the skill never triggers."""
    source = bundled_skill_dir()
    assert source is not None
    text = (source / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\n")
    head = text.split("---", 2)[1]
    assert f"name: {SKILL_NAME}" in head
    assert "description:" in head


def _heading_anchors(markdown: str) -> set[str]:
    """GitHub-style heading slugs: lowercase, punctuation dropped, spaces to hyphens."""
    import re

    return {
        re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")
        for heading in re.findall(r"^#+ (.+)$", markdown, flags=re.MULTILINE)
    }


def test_every_reference_link_resolves() -> None:
    """A dead link or #anchor sends the agent looking for a file or section that is not there."""
    import re

    source = bundled_skill_dir()
    assert source is not None
    missing = []
    for doc in [source / "SKILL.md", *sorted((source / "references").glob("*.md"))]:
        for target in re.findall(r"\]\(([\w./-]+\.md(?:#[\w-]+)?)\)", doc.read_text("utf-8")):
            path, _, anchor = target.partition("#")
            linked = doc.parent / path
            if not linked.is_file() or (
                anchor and anchor not in _heading_anchors(linked.read_text("utf-8"))
            ):
                missing.append(f"{doc.name} -> {target}")
    assert not missing, f"Skill links to missing files or sections: {missing}"


def test_install_writes_the_tree(tmp_path: Path) -> None:
    report = SkillService().install(path=tmp_path)
    assert report.ok, report.diagnostics
    assert report.installed == [str(tmp_path / SKILL_NAME), str(tmp_path / "arcavex-workspace")]
    assert report.companions == ["arcavex-workspace"]
    assert (tmp_path / "arcavex-workspace" / "scripts" / "workspace.py").is_file()
    assert (tmp_path / "arcavex-workspace" / "assets" / "kit" / "registry.json").is_file()
    assert (tmp_path / SKILL_NAME / "SKILL.md").is_file()
    assert (tmp_path / SKILL_NAME / "references" / "extending.md").is_file()


def test_reinstall_without_force_is_refused(tmp_path: Path) -> None:
    """A user may have edited the installed copy; overwriting silently would discard that."""
    service = SkillService()
    assert service.install(path=tmp_path).ok
    second = service.install(path=tmp_path)
    assert second.installed == []
    assert any(d.code == "ARC-SKL-003" for d in second.diagnostics)


def test_a_missing_companion_is_added_without_force(tmp_path: Path) -> None:
    """An engine upgrade brings a skill the earlier install did not have."""
    import shutil

    service = SkillService()
    service.install(path=tmp_path)
    shutil.rmtree(tmp_path / "arcavex-workspace")
    report = service.install(path=tmp_path)
    assert report.ok
    assert report.installed == [str(tmp_path / "arcavex-workspace")]


def test_force_overwrites(tmp_path: Path) -> None:
    service = SkillService()
    service.install(path=tmp_path)
    marker = tmp_path / SKILL_NAME / "SKILL.md"
    marker.write_text("edited", encoding="utf-8")
    report = service.install(path=tmp_path, force=True)
    assert report.ok
    assert marker.read_text(encoding="utf-8") != "edited"


def test_unknown_target_is_named(tmp_path: Path) -> None:
    report = SkillService().install(targets=["emacs"])
    assert not report.ok
    diag = report.diagnostics[0]
    assert diag.code == "ARC-SKL-001"
    assert "emacs" in diag.message
    assert diag.hint is not None and "claude-code" in diag.hint


def test_alias_resolves_to_its_destination(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    report = SkillService().install(targets=["codex"], project=True)
    assert report.ok, report.diagnostics
    assert (tmp_path / ".agents" / "skills" / SKILL_NAME / "SKILL.md").is_file()


def test_list_targets_writes_nothing(tmp_path: Path) -> None:
    report = SkillService().list_targets(tmp_path)
    assert report.ok
    assert report.installed == []
    assert not (tmp_path / SKILL_NAME).exists()


def test_presets_match_the_documented_layouts() -> None:
    """Both destinations come from vendor documentation, so both are verified.

    The Agent Skills standard fixes the file format, not the install path: Claude Code reads
    `.claude/skills` and Codex/ChatGPT read `.agents/skills`.
    """
    targets = {t.key: t for t in SkillService().list_targets().targets}
    assert set(targets) == {"claude-code", "agents"}
    assert all(t.verified for t in targets.values())
    assert targets["claude-code"].path.replace("\\", "/").endswith(".claude/skills/" + SKILL_NAME)
    assert targets["agents"].path.replace("\\", "/").endswith(".agents/skills/" + SKILL_NAME)


@pytest.mark.parametrize("alias", ["codex", "chatgpt"])
def test_codex_and_chatgpt_are_aliases_of_one_destination(
    alias: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """They implement the same standard at the same path; two entries would install twice."""
    monkeypatch.chdir(tmp_path)
    report = SkillService().install(targets=[alias], project=True)
    assert report.ok, report.diagnostics
    base = tmp_path / ".agents" / "skills"
    assert report.installed == [str(base / SKILL_NAME), str(base / "arcavex-workspace")]
    assert len(SkillService().list_targets().targets) == 2


def test_project_scope_installs_beside_the_repository(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """--project puts the skill in the working directory so it travels with a clone."""
    monkeypatch.chdir(tmp_path)
    report = SkillService().install(targets=["agents"], project=True)
    assert report.ok, report.diagnostics
    assert (tmp_path / ".agents" / "skills" / SKILL_NAME / "SKILL.md").is_file()


def test_targets_are_not_under_arcavex_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A harness reads skills from its own config dir, not from ARCAVEX_HOME."""
    monkeypatch.setenv("ARCAVEX_HOME", str(tmp_path / "engine-home"))
    paths = [t.path for t in SkillService().list_targets().targets]
    assert all(str(tmp_path) not in p for p in paths), paths


def test_facade_exposes_install(tmp_path: Path) -> None:
    """The CLI reaches this through kernel.api, so the facade must carry it end to end."""
    report = build_facade().install_skill(path=tmp_path)
    assert report.ok, report.diagnostics
    assert (tmp_path / SKILL_NAME / "SKILL.md").is_file()
