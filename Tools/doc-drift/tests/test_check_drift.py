"""check_drift.py tests, against a throwaway temp git repo -- never the real AIAgentCoreRules
history.

    python3 -m unittest discover -s Tools/doc-drift/tests -p 'test_*.py'
"""
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

TOOL_DIR = Path(__file__).resolve().parents[1]
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import check_drift  # noqa: E402


def run(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return result.stdout.strip()


class DriftRepoTests(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        run(self.repo, "init", "-q")
        run(self.repo, "config", "user.email", "test@example.com")
        run(self.repo, "config", "user.name", "Test")

        (self.repo / "src.md").write_text("one\n")
        (self.repo / "Documentation").mkdir()
        (self.repo / "Documentation" / "doc.md").write_text("mirrors src.md\n")
        run(self.repo, "add", ".")
        run(self.repo, "commit", "-q", "-m", "initial")
        self.sha_before = run(self.repo, "rev-parse", "HEAD")

        (self.repo / "src.md").write_text("one\ntwo\n")
        run(self.repo, "add", ".")
        run(self.repo, "commit", "-q", "-m", "change src")
        self.sha_after = run(self.repo, "rev-parse", "HEAD")

        self.registry_path = self.repo / "doc_reviews.json"
        self.patches = [
            mock.patch.object(check_drift, "REPO_ROOT", self.repo),
            mock.patch.object(check_drift, "REVIEWS_FILE", self.registry_path),
            mock.patch.object(check_drift, "DOCUMENTATION_DIR", self.repo / "Documentation"),
        ]
        for patch in self.patches:
            patch.start()
            self.addCleanup(patch.stop)

    def write_registry(self, reviews):
        check_drift.save_registry({"about": "test", "reviews": reviews})

    def test_changed_source_flags_drift(self):
        self.write_registry([
            {"doc": "Documentation/doc.md", "sources": ["src.md"], "confirmed_sha": self.sha_before},
        ])
        results = check_drift.check_all()
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0]["drifted"])
        self.assertEqual(results[0]["changed_sources"], ["src.md"])

    def test_confirmed_at_head_is_clean(self):
        self.write_registry([
            {"doc": "Documentation/doc.md", "sources": ["src.md"], "confirmed_sha": self.sha_after},
        ])
        results = check_drift.check_all()
        self.assertFalse(results[0]["drifted"])
        self.assertEqual(results[0]["changed_sources"], [])

    def test_unknown_confirmed_sha_is_stale_and_drifted(self):
        self.write_registry([
            {"doc": "Documentation/doc.md", "sources": ["src.md"], "confirmed_sha": "0" * 40},
        ])
        results = check_drift.check_all()
        self.assertTrue(results[0]["drifted"])
        self.assertTrue(results[0]["stale_base"])
        self.assertEqual(results[0]["changed_sources"], ["src.md"])

    def test_confirm_pins_to_head_and_clears_drift(self):
        self.write_registry([
            {"doc": "Documentation/doc.md", "sources": ["src.md"], "confirmed_sha": self.sha_before, "note": "old"},
        ])
        entry = check_drift.record_confirmation("Documentation/doc.md", "fixed")
        self.assertEqual(entry["confirmed_sha"], self.sha_after)
        self.assertEqual(entry["note"], "fixed")
        results = check_drift.check_all()
        self.assertFalse(results[0]["drifted"])

    def test_confirm_unknown_doc_raises(self):
        self.write_registry([])
        with self.assertRaises(KeyError):
            check_drift.record_confirmation("Documentation/missing.md", "note")

    def test_unregistered_docs_lists_untracked_pages(self):
        (self.repo / "Documentation" / "other.md").write_text("untracked\n")
        self.write_registry([
            {"doc": "Documentation/doc.md", "sources": ["src.md"], "confirmed_sha": self.sha_after},
        ])
        pages = check_drift.unregistered_docs()
        self.assertEqual(pages, ["Documentation/other.md"])

    def test_unregistered_docs_searches_nested_folders_across_multiple_roots(self):
        (self.repo / "Documentation" / "other.md").write_text("untracked\n")
        nested = self.repo / "Assets" / "Scripts" / "Feature"
        nested.mkdir(parents=True)
        (nested / "README.md").write_text("feature readme\n")
        registry_dir = self.repo / "registry"
        project = check_drift.project_for(self.repo, registry_dir, documentation_roots=[
            self.repo / "Documentation", self.repo / "Assets" / "Scripts",
        ])
        check_drift.save_registry({"about": "test", "reviews": [
            {"doc": "Documentation/doc.md", "sources": ["src.md"], "confirmed_sha": self.sha_after},
        ]}, project)
        pages = check_drift.unregistered_docs(project)
        self.assertEqual(pages, ["Assets/Scripts/Feature/README.md", "Documentation/other.md"])

    def test_project_for_builds_an_independent_project(self):
        other_repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, other_repo)
        run(other_repo, "init", "-q")
        run(other_repo, "config", "user.email", "test@example.com")
        run(other_repo, "config", "user.name", "Test")
        (other_repo / "other-src.md").write_text("one\n")
        (other_repo / "Documentation").mkdir()
        (other_repo / "Documentation" / "other-doc.md").write_text("mirrors other-src.md\n")
        run(other_repo, "add", ".")
        run(other_repo, "commit", "-q", "-m", "initial")
        other_sha = run(other_repo, "rev-parse", "HEAD")

        other_registry_dir = other_repo / "registry"
        other_project = check_drift.project_for(other_repo, other_registry_dir)
        check_drift.save_registry({"about": "other", "reviews": [
            {"doc": "Documentation/other-doc.md", "sources": ["other-src.md"], "confirmed_sha": other_sha},
        ]}, other_project)

        # The default (patched to self.repo) project is untouched by the other project's write.
        self.write_registry([
            {"doc": "Documentation/doc.md", "sources": ["src.md"], "confirmed_sha": self.sha_after},
        ])
        self.assertEqual([e["doc"] for e in check_drift.check_all()], ["Documentation/doc.md"])
        other_results = check_drift.check_all(other_project)
        self.assertEqual(len(other_results), 1)
        self.assertFalse(other_results[0]["drifted"])
        self.assertTrue((other_registry_dir / "doc_reviews.json").is_file())

    def test_cli_report_exits_nonzero_when_drifted(self):
        self.write_registry([
            {"doc": "Documentation/doc.md", "sources": ["src.md"], "confirmed_sha": self.sha_before},
        ])
        buf = io.StringIO()
        with mock.patch.object(sys, "argv", ["check_drift.py"]), redirect_stdout(buf):
            exit_code = check_drift.main()
        self.assertEqual(exit_code, 1)
        self.assertIn("DRIFTED", buf.getvalue())

    def test_cli_doc_filter_unknown_doc_errors(self):
        self.write_registry([])
        with mock.patch.object(sys, "argv", ["check_drift.py", "--doc", "Documentation/nope.md"]):
            exit_code = check_drift.main()
        self.assertEqual(exit_code, 2)

    def test_cli_confirm_with_project_flag_targets_that_projects_registry(self):
        import json as _json
        config_path = self.repo / "ai-agent-core.json"
        config_path.write_text(_json.dumps({
            "schema_version": 1,
            "paths": {"features": "Assets/GitIgnoreAssets/Features",
                      "design_documents": "Assets/GitIgnoreAssets/DesignDocuments",
                      "doc_drift": "Assets/GitIgnoreAssets/DocDrift"},
        }))
        registry_dir = self.repo / "Assets" / "GitIgnoreAssets" / "DocDrift"
        registry_dir.mkdir(parents=True)
        (registry_dir / "doc_reviews.json").write_text(_json.dumps({"about": "t", "reviews": [
            {"doc": "Documentation/doc.md", "sources": ["src.md"], "confirmed_sha": self.sha_before},
        ]}))
        with mock.patch.object(sys, "argv", ["check_drift.py", "--confirm", "Documentation/doc.md",
                                              "--project", str(self.repo)]):
            exit_code = check_drift.main()
        self.assertEqual(exit_code, 0)
        updated = _json.loads((registry_dir / "doc_reviews.json").read_text())
        self.assertEqual(updated["reviews"][0]["confirmed_sha"], self.sha_after)


if __name__ == "__main__":
    unittest.main()
