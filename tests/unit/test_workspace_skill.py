"""The arcavex-workspace skill's scripts: setup tracker, option pages, scaffold, quick start."""

from __future__ import annotations

import base64
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "arcavex-workspace"
SCRIPTS = SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))

import engine_pin  # noqa: E402
import feedback_page  # noqa: E402
from ruamel.yaml import YAML  # noqa: E402

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class ChecklistTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.org = Path(self.tmp.name) / "acme"
        done = run("checklist.py", "init", "--dir", str(self.org), "--name", "Acme Society")
        self.assertEqual(done.returncode, 0, done.stderr)

    def tearDown(self):
        self.tmp.cleanup()

    def cl(self, *args: str) -> subprocess.CompletedProcess:
        return run("checklist.py", args[0], "--dir", str(self.org), *args[1:])

    def state(self) -> dict:
        return json.loads((self.org / "setup" / "state.json").read_text(encoding="utf-8"))

    def test_init_creates_tracker_and_slug(self):
        state = self.state()
        self.assertEqual(state["org"]["slug"], "acme-society")
        self.assertEqual(len(state["items"]), 23)
        self.assertTrue((self.org / "SETUP.md").is_file())
        self.assertTrue((self.org / "setup" / "rounds").is_dir())

    def test_init_refuses_to_restart(self):
        again = run("checklist.py", "init", "--dir", str(self.org), "--name", "Acme Society")
        self.assertNotEqual(again.returncode, 0)
        self.assertIn("resume", again.stderr)

    def test_status_names_next_open_item_in_order(self):
        self.assertIn("Next: c1", self.cl("status").stdout)
        self.cl("set", "c1", "--status", "described", "--value", "community group")
        self.assertIn("Next: c2", self.cl("status").stdout)

    def test_skip_requires_a_reason(self):
        bare = self.cl("set", "m12", "--status", "na")
        self.assertNotEqual(bare.returncode, 0)
        ok = self.cl("set", "m12", "--status", "na", "--note", "no ornament in use")
        self.assertEqual(ok.returncode, 0, ok.stderr)

    def test_profile_change_clears_confirmation(self):
        self.cl("profile", "type=company", "summary=A company.")
        self.cl("profile", "--confirm")
        self.assertTrue(self.state()["profile"]["confirmed"])
        self.cl("profile", "purpose=events")
        self.assertFalse(self.state()["profile"]["confirmed"])
        self.assertNotEqual(self.cl("profile", "colour=red").returncode, 0)

    def test_round_lifecycle_and_cap(self):
        for n in (1, 2, 3):
            opened = self.cl(
                "round", "open", "m8", "--topic", "Colour", "--page", f"setup/rounds/m8-{n}.html"
            )
            self.assertEqual(opened.returncode, 0, opened.stderr)
            self.assertEqual(self.state()["items"]["m8"]["status"], "exploring")
            double = self.cl("round", "open", "m8", "--topic", "Colour", "--page", "x.html")
            self.assertNotEqual(double.returncode, 0)
            self.cl("round", "close", "m8", "--feedback", "choice none", "--outcome", "another")
            self.assertEqual(self.state()["items"]["m8"]["status"], "unsure")
        fourth = self.cl("round", "open", "m8", "--topic", "Colour", "--page", "x.html")
        self.assertNotEqual(fourth.returncode, 0)
        self.assertIn("deferred", fourth.stderr)

    def test_round_decided_sets_source(self):
        self.cl("round", "open", "m10", "--topic", "Type", "--page", "p.html")
        self.assertIn("Open round: m10", self.cl("status").stdout)
        self.cl("round", "close", "m10", "--feedback", "choice B", "--outcome", "decided")
        item = self.state()["items"]["m10"]
        self.assertEqual((item["status"], item["source"]), ("decided", "decided"))

    def test_phase_tracking(self):
        self.assertIn("Phase: orient", self.cl("status").stdout)
        self.cl("phase", "orient", "--done")
        self.assertIn("Phase: context", self.cl("status").stdout)
        self.assertNotEqual(self.cl("phase", "git", "--skip").returncode, 0)
        self.assertEqual(self.cl("phase", "git", "--skip", "--note", "local only").returncode, 0)

    def test_brand_keeps_sources_and_open_questions(self):
        self.cl(
            "set",
            "m8",
            "--status",
            "supplied",
            "--source",
            "supplied",
            "--value",
            "Forest #0D3B25 dark field",
        )
        self.cl(
            "set",
            "m10",
            "--status",
            "described",
            "--source",
            "observed",
            "--value",
            "Archivo Black headlines",
        )
        self.cl("set", "m13", "--status", "deferred", "--note", "no device agreed")
        self.cl("set", "m12", "--status", "na", "--note", "none")
        self.assertEqual(self.cl("brand").returncode, 0)
        brand = (self.org / "brand" / "BRAND.md").read_text(encoding="utf-8")
        self.assertIn("Source: supplied", brand)
        self.assertIn("Source: observed", brand)
        self.assertIn("Signature device: no device agreed", brand)
        self.assertNotIn("### Motifs and pattern", brand)
        self.assertNotEqual(self.cl("brand").returncode, 0)  # will not overwrite

    def test_setup_md_shows_statuses(self):
        self.cl("set", "m9", "--status", "unsure", "--note", "bright or muted?")
        text = (self.org / "SETUP.md").read_text(encoding="utf-8")
        self.assertIn("[?] `m9` **Colour mood**", text)


class FeedbackPageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "a.png").write_bytes(PNG_1X1)
        self.spec = {
            "org": "Acme Society",
            "item": "m8",
            "round": 1,
            "topic": "Colour roles",
            "intro": "Pick one.",
            "options": [
                {
                    "id": "A",
                    "title": "Deep",
                    "image": "a.png",
                    "swatches": [{"hex": "#0D3B25", "role": "dark field"}],
                },
                {
                    "id": "B",
                    "title": "Light </script><b>x</b>",
                    "specimens": [{"family": "Inter", "text": "Headline"}],
                },
            ],
            "questions": ["Keep the red?"],
        }

    def tearDown(self):
        self.tmp.cleanup()

    def test_page_is_self_contained(self):
        html = feedback_page.build(json.loads(json.dumps(self.spec)), self.dir)
        self.assertIn("data:image/png;base64,", html)
        self.assertNotIn('"a.png"', html)
        self.assertIn('id="copy"', html)
        self.assertIn("type: 'color'", html)  # swatches are editable
        self.assertIn('id="add-own"', html)  # and the user can add colours
        self.assertIn("' colours: '", html)  # edits are reported in the feedback
        self.assertIn("=== ARCAVEX SETUP FEEDBACK ===", html)
        self.assertNotRegex(html, r'(src|href)="https?://')
        self.assertNotIn("__SPEC_JSON__", html)

    def test_spec_cannot_break_out_of_script_tag(self):
        html = feedback_page.build(json.loads(json.dumps(self.spec)), self.dir)
        start = html.index('<script id="spec"')
        end = html.index("</script>", start)
        payload = html[html.index(">", start) + 1 : end]
        self.assertEqual(json.loads(payload)["options"][1]["title"], "Light </script><b>x</b>")

    def test_cli_writes_file_and_rejects_bad_specs(self):
        spec_path = self.dir / "round.json"
        spec_path.write_text(json.dumps(self.spec), encoding="utf-8")
        out = self.dir / "out" / "page.html"
        done = run("feedback_page.py", "--spec", str(spec_path), "--out", str(out))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(out.is_file())

        self.spec["options"] = self.spec["options"][:1]
        spec_path.write_text(json.dumps(self.spec), encoding="utf-8")
        self.assertNotEqual(
            run("feedback_page.py", "--spec", str(spec_path), "--out", str(out)).returncode, 0
        )

        self.spec["options"] = [{"id": "A", "title": "x"}, {"id": "B", "title": "y"}]
        spec_path.write_text(json.dumps(self.spec), encoding="utf-8")
        empty = run("feedback_page.py", "--spec", str(spec_path), "--out", str(out))
        self.assertIn("nothing to look at", empty.stderr)


class ScaffoldTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.org = Path(self.tmp.name) / "acme"
        run("checklist.py", "init", "--dir", str(self.org), "--name", "Acme Society")
        run("checklist.py", "profile", "--dir", str(self.org), "type=community group")

    def tearDown(self):
        self.tmp.cleanup()

    def test_scaffold_from_tracker(self):
        done = run(
            "scaffold.py",
            "--dir",
            str(self.org),
            "--locales",
            "en,fa",
            "--formats",
            "square:1080x1080,story:1080x1920",
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        for rel in (
            "org.yaml",
            "AGENTS.md",
            "CLAUDE.md",
            "registry.json",
            "README.md",
            "skills/design-start/SKILL.md",
            ".agents/skills/design-render/SKILL.md",
            ".pi/skills/design-new-template/SKILL.md",
            ".claude/skills/design-start/SKILL.md",
            "tools/font-finder.py",
            "assets/provenance.yaml",
            "templates/README.md",
        ):
            self.assertTrue((self.org / rel).is_file(), rel)
        self.assertTrue((self.org / "assets" / "logos").is_dir())
        org_yaml = (self.org / "org.yaml").read_text(encoding="utf-8")
        self.assertIn('name: "Acme Society"', org_yaml)
        self.assertIn('- "fa"', org_yaml)
        self.assertIn('{name: "story", width: 1080, height: 1920}', org_yaml)
        self.assertIn('type: "community group"', org_yaml)
        readme = (self.org / "README.md").read_text(encoding="utf-8")
        self.assertIn("Acme Society Graphics", readme)
        self.assertNotIn("{{", readme)
        self.assertEqual(
            json.loads((self.org / "registry.json").read_text(encoding="utf-8"))["templates"], []
        )
        self.assertFalse(list(self.org.rglob("SKILL.kit.md")))
        self.assertFalse((self.org / ".git").exists())

    def test_scaffold_never_overwrites_without_force(self):
        run("scaffold.py", "--dir", str(self.org))
        (self.org / "org.yaml").write_text("edited: true\n", encoding="utf-8")
        again = run("scaffold.py", "--dir", str(self.org))
        self.assertIn("Kept existing", again.stdout)
        self.assertEqual((self.org / "org.yaml").read_text(encoding="utf-8"), "edited: true\n")
        run("scaffold.py", "--dir", str(self.org), "--force")
        self.assertIn("Acme Society", (self.org / "org.yaml").read_text(encoding="utf-8"))

    def test_kit_holds_no_other_org(self):
        for path in (SKILL / "assets" / "kit").rglob("*"):
            if path.is_file() and path.suffix in (".md", ".json", ".yaml"):
                self.assertNotIn("ipen", path.read_text(encoding="utf-8").lower(), path)

    def test_bad_format_is_rejected(self):
        self.assertNotEqual(
            run("scaffold.py", "--dir", str(self.org), "--formats", "square").returncode, 0
        )


class EnginePinTest(unittest.TestCase):
    def test_picks_highest_release_and_peeled_commit(self):
        out = "\n".join(
            [
                "aaa1\trefs/tags/engine-v0.1.0",
                "bbb2\trefs/tags/engine-v0.10.0",
                "ccc3\trefs/tags/engine-v0.10.0^{}",
                "ddd4\trefs/tags/engine-v0.9.3",
                "eee5\trefs/tags/desktop-v9.9.9",
                "fff6\trefs/tags/nightly",
            ]
        )
        self.assertEqual(engine_pin.pick_latest_tag(out), ("engine-v0.10.0", "ccc3"))

    def test_no_release_tags(self):
        self.assertIsNone(engine_pin.pick_latest_tag("abc\trefs/tags/nightly\n"))
        self.assertIsNone(engine_pin.pick_latest_tag(""))

    def test_lock_text_flags_head_pin_and_binary_gap(self):
        lock = {
            "repo": "r",
            "ref": "HEAD",
            "ref_kind": "head",
            "commit": "c" * 40,
            "placed": "shallow clone",
            "pinned_on": "2026-01-01",
            "source_commands": ["font"],
            "binary": {"found": False},
            "binary_missing_commands": ["font"],
        }
        text = engine_pin.render_lock(lock)
        self.assertIn("No release tag was found", text)
        self.assertIn("`font`", text)


class QuickStartTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "workspaces"

    def tearDown(self):
        self.tmp.cleanup()

    def new(self, name: str, *args: str) -> subprocess.CompletedProcess:
        return run("workspace.py", "new", "--root", str(self.root), "--name", name, *args)

    def test_name_alone_is_enough_and_nothing_is_invented(self):
        done = self.new("Riverside Makers")
        self.assertEqual(done.returncode, 0, done.stderr)
        org = self.root / "Riverside-Makers"
        self.assertTrue((org / "skills" / "design-start" / "SKILL.md").is_file())
        state = json.loads((org / "setup" / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["items"]["m8"]["status"], "deferred")
        self.assertEqual(state["items"]["m6"]["source"], "decided")
        self.assertFalse(state["profile"]["confirmed"])
        brand = (org / "brand" / "BRAND.md").read_text(encoding="utf-8")
        self.assertIn("- Colour roles: quick start: not asked yet", brand)
        status = run("checklist.py", "status", "--dir", str(org)).stdout
        self.assertIn("Phase: starter", status)

    def test_supplied_material_is_recorded_with_provenance(self):
        logo = Path(self.tmp.name) / "logo.png"
        logo.write_bytes(PNG_1X1)
        done = self.new(
            "Acme",
            "--color",
            "#0D3B25=dark field",
            "--logo",
            str(logo),
            "--locales",
            "en,fa",
            "--about",
            "a book club",
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        org = self.root / "Acme"
        self.assertEqual((org / "assets" / "logos" / "logo.png").read_bytes(), PNG_1X1)
        ledger = YAML(typ="safe").load((org / "assets" / "provenance.yaml").read_text("utf-8"))
        self.assertEqual(ledger["entries"][0]["path"], "logos/logo.png")
        self.assertIn("UNVERIFIED", ledger["entries"][0]["rights"])
        facts = YAML(typ="safe").load((org / "org.yaml").read_text("utf-8"))
        self.assertEqual(facts["locales"], ["en", "fa"])
        self.assertEqual(facts["profile"]["type"], "a book club")
        self.assertIn("#0D3B25 (dark field)", (org / "brand" / "BRAND.md").read_text("utf-8"))

    def test_a_refusal_leaves_nothing_behind(self):
        for bad in (("--logo", "missing.png"), ("--color", "green"), ("--formats", "square")):
            self.assertNotEqual(self.new("Acme", *bad).returncode, 0, bad)
            self.assertFalse((self.root / "Acme").exists(), bad)

    def test_an_existing_workspace_is_never_touched(self):
        self.new("Acme")
        marker = self.root / "Acme" / "org.yaml"
        marker.write_text("mine: true\n", encoding="utf-8")
        self.assertNotEqual(self.new("Acme").returncode, 0)
        self.assertEqual(marker.read_text(encoding="utf-8"), "mine: true\n")

    def test_list_finds_workspaces_in_any_script(self):
        self.new("Acme")
        self.new("کتابخانه")
        (self.root / "not-a-workspace").mkdir()
        broken = self.root / "broken"
        broken.mkdir()
        (broken / "registry.json").write_text("{", encoding="utf-8")
        done = run("workspace.py", "list", "--root", str(self.root), "--json")
        self.assertEqual(done.returncode, 0, done.stderr)
        names = {w["name"] for w in json.loads(done.stdout)["workspaces"]}
        self.assertEqual(names, {"Acme", "کتابخانه", "broken"})


class SkillTest(unittest.TestCase):
    def test_kit_skills_are_not_discoverable_inside_this_skill(self):
        self.assertEqual([p.parent.name for p in SKILL.rglob("SKILL.md")], ["arcavex-workspace"])
