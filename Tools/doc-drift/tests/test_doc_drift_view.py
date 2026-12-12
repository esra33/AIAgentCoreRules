"""doc_drift_view.py tests, against a throwaway temp git repo -- never the real AIAgentCoreRules
history. Mirrors test_check_drift.py's DriftRepoTests setup.

    python3 -m unittest discover -s Tools/doc-drift/tests -p 'test_*.py'
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOL_DIR = Path(__file__).resolve().parents[1]
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import check_drift  # noqa: E402
import doc_drift_view  # noqa: E402


def run(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return result.stdout.strip()


class ProjectModelTests(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        run(self.repo, "init", "-q")
        run(self.repo, "config", "user.email", "test@example.com")
        run(self.repo, "config", "user.name", "Test")

        (self.repo / "src.md").write_text("one\n")
        (self.repo / "Documentation").mkdir()
        (self.repo / "Documentation" / "doc.md").write_text("mirrors src.md\n")
        (self.repo / "Documentation" / "other.md").write_text("mirrors nothing\n")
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

    def test_build_project_model_counts_drifted_entries(self):
        self.write_registry([
            {"doc": "Documentation/doc.md", "sources": ["src.md"], "confirmed_sha": self.sha_before},
            {"doc": "Documentation/other.md", "sources": [], "confirmed_sha": self.sha_after},
        ])
        model = doc_drift_view.build_project_model()
        self.assertEqual(len(model["entries"]), 2)
        self.assertEqual(model["drifted_count"], 1)

    def test_build_project_model_empty_registry(self):
        self.write_registry([])
        model = doc_drift_view.build_project_model()
        self.assertEqual(model, {"entries": [], "drifted_count": 0})

    def test_watched_paths_all_includes_registry_and_every_entrys_sources(self):
        self.write_registry([
            {"doc": "Documentation/doc.md", "sources": ["src.md"], "confirmed_sha": self.sha_after},
        ])
        watched = doc_drift_view.watched_paths_all()
        self.assertIn(self.registry_path, watched)
        self.assertIn(self.repo / "src.md", watched)

    def test_resolve_drift_builds_a_prompt_naming_the_doc_and_changed_sources(self):
        self.write_registry([
            {"doc": "Documentation/doc.md", "sources": ["src.md"], "confirmed_sha": self.sha_before},
        ])
        with mock.patch.object(doc_drift_view.resume_launch, "spawn_terminal") as spawn:
            spawn.return_value = "bash /tmp/launcher"
            result = doc_drift_view.resolve_drift(self.repo, "Documentation/doc.md")
        self.assertEqual(result["run"], "bash /tmp/launcher")
        prompt = spawn.call_args.args[1][-1]
        self.assertIn("Documentation/doc.md", prompt)
        self.assertIn("src.md", prompt)
        self.assertIn("check_drift.py", prompt)

    def test_resolve_drift_unknown_doc_raises(self):
        self.write_registry([])
        with self.assertRaises(ValueError):
            doc_drift_view.resolve_drift(self.repo, "Documentation/missing.md")


if __name__ == "__main__":
    unittest.main()
