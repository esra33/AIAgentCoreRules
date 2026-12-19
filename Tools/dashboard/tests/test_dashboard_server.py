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
import time
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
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


class CompileMetaRetroRouteTests(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo, ignore_errors=True)
        self.config_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.config_dir, ignore_errors=True)
        patcher = mock.patch.dict('os.environ', {'DASHBOARD_CONFIG_DIR': str(self.config_dir)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_retro(self, folder):
        session_dir = self.repo / 'GitIgnoreReports' / 'Sessions' / folder
        session_dir.mkdir(parents=True, exist_ok=True)
        (session_dir / 'session.json').write_text(json.dumps({"project_dir": str(self.repo)}))
        (session_dir / 'retro.md').write_text(
            "# Retro\n\n## Proposed changes\n| # | File | Change | Why |\n| 1 | a.py | tweak | because |\n")

    def start_server(self):
        server = dashboard_server.view._bind_server(
            functools.partial(dashboard_server.DashboardHandler, repo_root=self.repo), None)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def request(self, origin):
        return Request(origin + "/api/compile-meta-retro", data=b"",
                        headers={"Origin": origin, "Content-Type": "application/json"})

    def test_rejects_a_request_without_the_dashboard_origin(self):
        self.write_retro("2026-01-01_0000_large-task_a")
        origin = self.start_server()
        request = Request(origin + "/api/compile-meta-retro", data=b"")
        with self.assertRaises(HTTPError) as error:
            urlopen(request)
        self.assertEqual(error.exception.code, 403)
        error.exception.close()

    def test_spawns_a_terminal_and_reports_the_open_count(self):
        self.write_retro("2026-01-01_0000_large-task_a")
        origin = self.start_server()
        with mock.patch.object(dashboard_server.agent_launch, "spawn_terminal", return_value="bash x") as spawn:
            with urlopen(self.request(origin)) as response:
                result = json.load(response)["result"]
        self.assertEqual(result["run"], "bash x")
        self.assertEqual(result["count"], 1)
        prompt = spawn.call_args.args[1][-1]
        self.assertIn("a.py", prompt)
        self.assertIn("MetaRetroCompile.md", prompt)

    def test_no_open_proposals_is_a_400(self):
        origin = self.start_server()
        with self.assertRaises(HTTPError) as error:
            urlopen(self.request(origin))
        self.assertEqual(error.exception.code, 400)
        error.exception.close()


class FeatureReviewRouteTests(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo, ignore_errors=True)

    def start_server(self):
        server = dashboard_server.view._bind_server(
            functools.partial(dashboard_server.DashboardHandler, repo_root=self.repo), None)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def test_rejects_a_request_without_the_dashboard_origin(self):
        origin = self.start_server()
        request = Request(origin + "/api/feature-review", data=b"")
        with self.assertRaises(HTTPError) as error:
            urlopen(request)
        self.assertEqual(error.exception.code, 403)
        error.exception.close()

    def test_starts_the_managed_preview_and_returns_its_url(self):
        origin = self.start_server()
        request = Request(origin + "/api/feature-review", data=b"",
                           headers={"Origin": origin, "Content-Type": "application/json"})

        command = [
            sys.executable, "-B", str(self.repo / "Tools" / "doc-review" / "doc_review.py"),
            "preview", "start", "--project", str(self.repo),
        ]
        completed = subprocess.CompletedProcess(
            command, 0, stdout="restarted (tool code changed)\nhttp://127.0.0.1:9999/\n",
        )
        with mock.patch.object(dashboard_server.subprocess, "run", return_value=completed) as launch:
            with urlopen(request) as response:
                result = json.load(response)
        launch.assert_called_once_with(command, capture_output=True, text=True, timeout=30, check=True)
        self.assertEqual(result["url"], "http://127.0.0.1:9999/")

    def test_a_startup_failure_is_reported_as_an_error(self):
        origin = self.start_server()
        request = Request(origin + "/api/feature-review", data=b"",
                           headers={"Origin": origin, "Content-Type": "application/json"})
        failure = subprocess.CalledProcessError(1, "doc_review.py", stderr="Preview startup failed\n")
        with mock.patch.object(dashboard_server.subprocess, "run", side_effect=failure):
            with self.assertRaises(HTTPError) as error:
                urlopen(request)
            self.assertEqual(error.exception.code, 500)
            body = json.load(error.exception)
        self.assertEqual(body["error"], "Preview startup failed")


class UsageRouteTests(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo, ignore_errors=True)
        self.config_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.config_dir, ignore_errors=True)
        patcher = mock.patch.dict('os.environ', {'DASHBOARD_CONFIG_DIR': str(self.config_dir)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_plan(self, captured_at, **limits):
        path = self.repo / 'GitIgnoreReports' / 'Sessions' / 'plan_usage.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"captured_at": captured_at, "rate_limits": limits}))

    def start_server(self):
        server = dashboard_server.view._bind_server(
            functools.partial(dashboard_server.DashboardHandler, repo_root=self.repo), None)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def test_no_capture_reports_no_plan(self):
        origin = self.start_server()
        with urlopen(origin + "/api/usage") as response:
            current = json.load(response)["current"]
        self.assertIsNone(current["plan"])

    def test_reports_the_latest_captured_plan_windows(self):
        self.write_plan(time.time() - 60, five_hour={"used_percentage": 57.0})
        origin = self.start_server()
        with urlopen(origin + "/api/usage") as response:
            current = json.load(response)["current"]
        self.assertEqual(57.0, current["plan"]["windows"][0]["used_percentage"])


if __name__ == "__main__":
    unittest.main()
