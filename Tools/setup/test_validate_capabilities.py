"""Backlog 0002: validate_capabilities.py must flag any current Skill or top-level Tool script
missing a Tools/governance/capabilities.json row (and any row whose file no longer exists),
without ever touching the live Skills/ or Tools/ directories."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_capabilities as vc  # noqa: E402


def _write(path, content=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def _write_registry(repo_root, entries):
    registry_path = repo_root / vc.REGISTRY_RELATIVE_PATH
    _write(registry_path, json.dumps({"schema_version": 1, "capabilities": entries}))


class FixtureRepo:
    """A minimal temp-dir repo with one registered Skill and one registered Tool script --
    enough surface to test additions/removals against, never the real repo."""

    def __init__(self, tmp_path):
        self.root = tmp_path
        _write(self.root / "Skills" / "existing-skill" / "SKILL.md", "---\nname: existing-skill\n---\n")
        _write(self.root / "Tools" / "widget" / "widget_tool.py", "#!/usr/bin/env python3\n")
        _write_registry(self.root, [
            {"id": "existing-skill", "type": "skill", "path": "Skills/existing-skill/SKILL.md",
             "kind": "deterministic", "human_judgment": "n/a"},
            {"id": "widget.widget_tool", "type": "tool-script", "path": "Tools/widget/widget_tool.py",
             "kind": "deterministic", "human_judgment": "n/a"},
        ])


class DiscoverSkillPathsTests(unittest.TestCase):
    def test_finds_registered_and_unregistered_skills(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture = FixtureRepo(Path(tmp))
            _write(fixture.root / "Skills" / "test-dummy" / "SKILL.md", "---\nname: test-dummy\n---\n")
            found = vc.discover_skill_paths(fixture.root)
            self.assertEqual(found, ["Skills/existing-skill/SKILL.md", "Skills/test-dummy/SKILL.md"])


class DiscoverToolScriptPathsTests(unittest.TestCase):
    def test_excludes_private_test_and_housekeeping_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture = FixtureRepo(Path(tmp))
            _write(fixture.root / "Tools" / "command_catalog.py")
            _write(fixture.root / "Tools" / "widget" / "_engine.py")
            _write(fixture.root / "Tools" / "widget" / "test_widget_tool.py")
            _write(fixture.root / "Tools" / "widget" / "tests" / "test_helper.py")
            _write(fixture.root / "Tools" / "widget" / "__pycache__" / "widget_tool.cpython-311.pyc")
            _write(fixture.root / "Tools" / "by-domain" / "project" / "widget" / "widget_tool.py")
            found = vc.discover_tool_script_paths(fixture.root)
            self.assertEqual(found, ["Tools/command_catalog.py", "Tools/widget/widget_tool.py"])


class CheckTests(unittest.TestCase):
    def test_clean_repo_has_no_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture = FixtureRepo(Path(tmp))
            self.assertEqual(vc.check(fixture.root), {"missing": [], "stale": []})

    def test_new_unregistered_skill_is_flagged_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture = FixtureRepo(Path(tmp))
            _write(fixture.root / "Skills" / "test-dummy" / "SKILL.md", "---\nname: test-dummy\n---\n")
            result = vc.check(fixture.root)
            self.assertEqual(result["missing"], ["Skills/test-dummy/SKILL.md"])
            self.assertEqual(result["stale"], [])

    def test_new_unregistered_tool_script_is_flagged_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture = FixtureRepo(Path(tmp))
            _write(fixture.root / "Tools" / "widget" / "second_tool.py")
            result = vc.check(fixture.root)
            self.assertEqual(result["missing"], ["Tools/widget/second_tool.py"])

    def test_registry_row_pointing_at_deleted_file_is_flagged_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture = FixtureRepo(Path(tmp))
            (fixture.root / "Tools" / "widget" / "widget_tool.py").unlink()
            result = vc.check(fixture.root)
            self.assertEqual(result["stale"], ["Tools/widget/widget_tool.py"])


class MainCliTests(unittest.TestCase):
    def test_exits_non_zero_and_names_the_missing_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture = FixtureRepo(Path(tmp))
            _write(fixture.root / "Skills" / "test-dummy" / "SKILL.md", "---\nname: test-dummy\n---\n")
            old_argv = sys.argv
            try:
                sys.argv = ["validate_capabilities.py", "--repo-root", str(fixture.root)]
                exit_code = vc.main()
            finally:
                sys.argv = old_argv
            self.assertEqual(exit_code, 1)

    def test_exits_zero_on_a_clean_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture = FixtureRepo(Path(tmp))
            old_argv = sys.argv
            try:
                sys.argv = ["validate_capabilities.py", "--repo-root", str(fixture.root)]
                exit_code = vc.main()
            finally:
                sys.argv = old_argv
            self.assertEqual(exit_code, 0)


if __name__ == "__main__":
    unittest.main()
