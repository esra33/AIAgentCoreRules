"""CLI and failure-path coverage for migrating host output locations."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import migrate_output_paths as migration
from project_config import CONFIG_NAME, DEFAULT_PATHS


class MigrationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.config = self.root / CONFIG_NAME

    def write(self, path, content):
        path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def run_cli(self, *args, success=True):
        command = [sys.executable, "-B", migration.__file__, "--project", self.root, *args]
        result = subprocess.run(command, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0 if success else 1, result.stderr)
        return result

    def test_preview_apply_and_repeat_without_existing_config(self):
        fixtures = {
            "features": ("Example/state.json", '{"status":"active"}'),
            "design_documents": ("Example.md", "# Example"),
            "doc_drift": ("doc_reviews.json", '{"reviews":[]}'),
        }
        targets = {
            "features": "GitIgnoreAIOutput",
            "design_documents": ".",
            "doc_drift": "Custom Output/Drift",
        }
        args = ["--features-dir", targets["features"], "--design-documents-dir",
                targets["design_documents"], "--doc-drift-dir", targets["doc_drift"]]
        for key, (file, content) in fixtures.items():
            self.write(Path(DEFAULT_PATHS[key]) / file, content)
        sidecar = self.write(Path(DEFAULT_PATHS["features"]) / "Example.meta", "guid: existing")
        self.assertIn("Preview only", self.run_cli(*args).stdout)
        self.assertFalse(self.config.exists())
        self.assertTrue(sidecar.exists())
        self.assertFalse((self.root / targets["features"]).exists())

        self.run_cli(*args, "--apply")
        saved = self.config.read_bytes()
        self.assertEqual(json.loads(saved)["paths"], targets)
        for key, (file, content) in fixtures.items():
            self.assertEqual((self.root / targets[key] / file).read_text(), content)
            self.assertFalse((self.root / DEFAULT_PATHS[key] / file).exists())
        self.assertEqual((self.root / targets["features"] / sidecar.name).read_text(), "guid: existing")
        self.assertIn("already records", self.run_cli(*args, "--apply").stdout)
        self.assertEqual(self.config.read_bytes(), saved)

    def test_backfill_materializes_paths_in_older_config(self):
        original = {"schema_version": 1, "paths": {"features": "Features", "extra": "kept"},
                    "systems": {"enabled": False}, "custom": True}
        self.write(CONFIG_NAME, json.dumps(original))
        self.run_cli("--apply")
        expected = dict(original, paths=DEFAULT_PATHS | original["paths"])
        self.assertEqual(json.loads(self.config.read_bytes()), expected)

    def test_collision_prevents_all_moves_and_the_config_write(self):
        feature = self.write(Path(DEFAULT_PATHS["features"]) / "Feature" / "state.json", "{}")
        registry = self.write(Path(DEFAULT_PATHS["doc_drift"]) / "doc_reviews.json", "{}")
        conflict = self.write("GitIgnoreAIOutput/doc_reviews.json", '{"keep":true}')
        error = self.run_cli("--features-dir", ".", "--doc-drift-dir", "GitIgnoreAIOutput",
                             "--apply", success=False).stderr
        self.assertIn("conflicts", error)
        self.assertTrue(feature.exists())
        self.assertTrue(registry.exists())
        self.assertEqual(conflict.read_text(), '{"keep":true}')
        self.assertFalse(self.config.exists())

    def test_config_only_can_switch_a_custom_source_after_manual_relocation(self):
        self.write(CONFIG_NAME, json.dumps({"schema_version": 1, "paths": {"features": "."},
                                           "publishable": False}))
        moved = self.write("GitIgnoreAIOutput/Feature/state.json", "{}")
        original = self.config.read_bytes()
        args = ["--features-dir", "GitIgnoreAIOutput", "--apply"]
        self.assertIn("custom source", self.run_cli(*args, success=False).stderr)
        self.assertEqual(self.config.read_bytes(), original)
        self.run_cli(*args, "--config-only")
        config = json.loads(self.config.read_bytes())
        self.assertFalse(config["publishable"])
        self.assertEqual(config["paths"]["features"], "GitIgnoreAIOutput")
        self.assertTrue(moved.exists())

    def test_publication_failure_restores_moved_outputs(self):
        original = self.write("Old/Feature/state.json", "{}").parent
        target = self.root / "New/Feature"
        with mock.patch.object(migration, "publish_config", side_effect=OSError("write failed")):
            with self.assertRaisesRegex(OSError, "write failed"):
                migration.apply_moves({target: original}, self.config, None, {})
        self.assertTrue((original / "state.json").exists())
        self.assertFalse(target.exists())
        self.assertFalse(self.config.exists())


if __name__ == "__main__":
    unittest.main()
