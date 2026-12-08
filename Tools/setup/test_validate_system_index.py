"""Backlog 0003: schema validation of ai-agent-core.json's optional `systems` section, and the
.asmdef / SystemIndex.md cross-check itself.

    python3 -m unittest discover -s Tools/setup -p 'test_*.py'
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import project_config as config
import validate_system_index as validator


class SchemaShapeTests(unittest.TestCase):
    """Backlog 0003 acceptance criterion #1."""

    def setUp(self):
        self.schema = validator.load_schema()

    def errors(self, instance):
        return validator.validate_against_schema(instance, self.schema)

    def test_current_two_key_shape_validates_unchanged(self):
        self.assertEqual(self.errors({"schema_version": 1, "paths": dict(config.DEFAULT_PATHS)}), [])

    def test_extra_top_level_keys_are_tolerated(self):
        # project_config.load_config never rejects unrelated top-level keys -- the schema must not either.
        instance = {"schema_version": 1, "paths": dict(config.DEFAULT_PATHS), "custom": {"keep": True}}
        self.assertEqual(self.errors(instance), [])

    def test_bad_schema_version_and_missing_paths_keys_are_rejected(self):
        for instance in (
            {"schema_version": 2, "paths": dict(config.DEFAULT_PATHS)},
            {"schema_version": 1, "paths": {}},
            {"schema_version": 1, "paths": {"features": "X"}},
            {"paths": dict(config.DEFAULT_PATHS)},
        ):
            with self.subTest(instance=instance):
                self.assertTrue(self.errors(instance))

    def test_systems_section_is_optional_and_well_formed_variants_validate(self):
        base = {"schema_version": 1, "paths": dict(config.DEFAULT_PATHS)}
        for systems in (
            {},
            {"enabled": False},
            {"index": "AIMetaData/SystemIndex.md"},
            {"systems_dir": "Assets/Scripts", "exclude": ["ThirdParty"]},
        ):
            with self.subTest(systems=systems):
                self.assertEqual(self.errors(dict(base, systems=systems)), [])

    def test_malformed_systems_section_is_rejected(self):
        base = {"schema_version": 1, "paths": dict(config.DEFAULT_PATHS)}
        for systems in (
            {"enabled": "false"},
            {"unknown_key": True},
            {"exclude": "NotAList"},
        ):
            with self.subTest(systems=systems):
                self.assertTrue(self.errors(dict(base, systems=systems)))


class DiscoverAndCrossCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()

    def write_system_index(self, text):
        index_dir = self.root / "AIMetaData"
        index_dir.mkdir(parents=True, exist_ok=True)
        (index_dir / "SystemIndex.md").write_text(text, encoding="utf-8")

    def write_asmdef(self, relative_path):
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")

    def test_no_host_layer_is_clean(self):
        result = validator.check(self.root)
        self.assertEqual(result["status"], "no-host-layer")
        self.assertEqual(result["missing"], [])
        self.assertEqual(result["schema_errors"], [])

    def test_host_layer_with_zero_systems_is_clean(self):
        self.write_system_index("# System index\n")
        result = validator.check(self.root)
        self.assertEqual(result["status"], "no-systems")
        self.assertEqual(result["missing"], [])

    def test_missing_entry_is_reported_explicitly(self):
        self.write_system_index("# System index\n\n- [Prizes](Systems/Prizes.md)\n")
        self.write_asmdef("Assets/Scripts/Prizes/Prizes.asmdef")
        self.write_asmdef("Assets/Scripts/Boards/Boards.asmdef")
        result = validator.check(self.root)
        self.assertEqual(result["status"], "gap")
        self.assertEqual(result["missing"], ["Boards"])
        self.assertEqual(result["systems_checked"], 2)
        self.assertIn("MISSING: system Boards has no SystemIndex.md entry", validator.format_report(result)[0])

    def test_wikilink_style_entry_counts_too(self):
        self.write_system_index("# System index\n\nSee [[Prizes]] for details.\n")
        self.write_asmdef("Assets/Scripts/Prizes/Prizes.asmdef")
        result = validator.check(self.root)
        self.assertEqual(result["status"], "ok")

    def test_companion_assemblies_fold_into_parent_system(self):
        self.write_system_index("# System index\n\n- [Prizes](Systems/Prizes.md)\n")
        self.write_asmdef("Assets/Scripts/Prizes/Prizes.asmdef")
        self.write_asmdef("Assets/Scripts/Prizes/Prizes.Tests.asmdef")
        self.write_asmdef("Assets/Scripts/Prizes/Editor/Prizes.Editor.asmdef")
        result = validator.check(self.root)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["systems_checked"], 1)

    def test_vendored_asmdef_is_excluded(self):
        self.write_system_index("# System index\n")
        self.write_asmdef("GitIgnoreExternals/AIAgentCoreRules/SomeTool/SomeTool.asmdef")
        self.write_asmdef("Library/PackageCache/some.pkg/Runtime/Vendor.asmdef")
        result = validator.check(self.root)
        self.assertEqual(result["status"], "no-systems")

    def test_systems_disabled_skips_the_check_even_with_a_real_gap(self):
        self.write_system_index("# System index\n")
        self.write_asmdef("Assets/Scripts/Boards/Boards.asmdef")
        (self.root / config.CONFIG_NAME).write_text(
            json.dumps({"schema_version": 1, "paths": dict(config.DEFAULT_PATHS), "systems": {"enabled": False}}),
            encoding="utf-8")
        result = validator.check(self.root)
        self.assertEqual(result["status"], "disabled")
        self.assertEqual(result["missing"], [])

    def test_systems_dir_and_index_overrides_are_honoured(self):
        (self.root / "Docs").mkdir()
        (self.root / "Docs" / "Index.md").write_text("- [Prizes](Systems/Prizes.md)\n", encoding="utf-8")
        self.write_asmdef("ScopedScan/Prizes/Prizes.asmdef")
        self.write_asmdef("Elsewhere/Boards/Boards.asmdef")
        (self.root / config.CONFIG_NAME).write_text(
            json.dumps({"schema_version": 1, "paths": dict(config.DEFAULT_PATHS),
                       "systems": {"index": "Docs/Index.md", "systems_dir": "ScopedScan"}}),
            encoding="utf-8")
        result = validator.check(self.root)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["systems_checked"], 1)

    def test_malformed_config_is_reported_as_a_schema_violation(self):
        (self.root / config.CONFIG_NAME).write_text(
            json.dumps({"schema_version": 1, "paths": dict(config.DEFAULT_PATHS), "systems": {"enabled": "nope"}}),
            encoding="utf-8")
        result = validator.check(self.root)
        self.assertTrue(result["schema_errors"])
        self.assertIn("SCHEMA:", validator.format_report(result)[0])

    def test_cli_exits_nonzero_and_names_the_gap(self):
        self.write_system_index("# System index\n\n- [Prizes](Systems/Prizes.md)\n")
        self.write_asmdef("Assets/Scripts/Prizes/Prizes.asmdef")
        self.write_asmdef("Assets/Scripts/Boards/Boards.asmdef")
        result = subprocess.run(
            [sys.executable, "-B", str(Path(validator.__file__)), "--project", str(self.root)],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("MISSING: system Boards", result.stdout)

    def test_cli_exits_zero_on_a_clean_standalone_project(self):
        result = subprocess.run(
            [sys.executable, "-B", str(Path(validator.__file__)), "--project", str(self.root)],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("standalone project", result.stdout)


if __name__ == "__main__":
    unittest.main()
