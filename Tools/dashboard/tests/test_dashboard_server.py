"""dashboard_server.py's own Doc Drift tab and routes -- against a throwaway temp registry
patched in as check_drift's default Project, never the real AIAgentCoreRules doc_reviews.json.

    python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'
"""
import functools
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock
from urllib.request import Request, urlopen

TOOL_DIR = Path(__file__).resolve().parents[1]
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import dashboard_server  # noqa: E402


def run(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return result.stdout.strip()


class DashboardDriftTests(unittest.TestCase):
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
        check_drift = dashboard_server.view.doc_drift_view.check_drift
        self.patches = [
            mock.patch.object(check_drift, "REPO_ROOT", self.repo),
            mock.patch.object(check_drift, "REVIEWS_FILE", self.registry_path),
            mock.patch.object(check_drift, "DOCUMENTATION_DIR", self.repo / "Documentation"),
        ]
        for patch in self.patches:
            patch.start()
            self.addCleanup(patch.stop)

    def write_registry(self, reviews):
        dashboard_server.view.doc_drift_view.check_drift.save_registry({"about": "test", "reviews": reviews})

    def start_server(self):
        server = dashboard_server.view._bind_server(
            functools.partial(dashboard_server.DashboardHandler, repo_root=self.repo), None)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def test_doc_drift_tab_is_last_and_labelled_for_aiagentcorerules(self):
        with mock.patch.object(dashboard_server, 'SECTIONS', ()):
            tabs = dashboard_server.dashboard_tabs(self.repo)
        self.assertEqual(tabs[-1]['title'], 'Doc Drift')
        self.assertEqual(tabs[-1]['kind'], 'project-drift')
        self.assertIn('AIAgentCoreRules', tabs[-1]['drift_label'])
        self.assertNotIn('drift_project', tabs[-1])

    def test_resync_doc_route_pins_confirmed_sha_to_head(self):
        self.write_registry([{"doc": "Documentation/doc.md", "sources": ["src.md"], "confirmed_sha": self.sha_before}])
        origin = self.start_server()
        request = Request(origin + "/api/resync-doc", data=json.dumps({"doc": "Documentation/doc.md"}).encode(),
                           headers={"Content-Type": "application/json"})
        with urlopen(request) as response:
            result = json.load(response)["result"]
        self.assertEqual(result["confirmed_sha"], self.sha_after)

    def test_resolve_drift_route_spawns_a_terminal(self):
        self.write_registry([{"doc": "Documentation/doc.md", "sources": ["src.md"], "confirmed_sha": self.sha_before}])
        origin = self.start_server()
        request = Request(origin + "/api/resolve-drift", data=json.dumps({"doc": "Documentation/doc.md"}).encode(),
                           headers={"Content-Type": "application/json"})
        with mock.patch.object(dashboard_server.view.doc_drift_view.resume_launch, "spawn_terminal",
                                return_value="bash x") as spawn:
            with urlopen(request) as response:
                result = json.load(response)["result"]
        self.assertEqual(result["run"], "bash x")
        prompt = spawn.call_args.args[1][-1]
        self.assertIn("Documentation/doc.md", prompt)
        self.assertNotIn("--project", prompt)


if __name__ == "__main__":
    unittest.main()
