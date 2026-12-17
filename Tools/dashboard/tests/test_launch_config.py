import functools
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard_server
import launch_config
import project_server
import resume_launch


class LaunchConfigTests(unittest.TestCase):
    def start_server(self, handler):
        server = dashboard_server.view._bind_server(handler, None)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def test_shared_settings_reload_and_recover(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.dict(os.environ, {"DASHBOARD_CONFIG_DIR": directory}):
                dashboard = self.start_server(functools.partial(
                    dashboard_server.DashboardHandler, repo_root=root))
                review = self.start_server(functools.partial(
                    project_server.ProjectHandler, project=root, features_root=root, doc_drift_root=root))

                def request(origin, path, body=None):
                    payload = None if body is None else json.dumps(body).encode()
                    req = Request(origin + path, data=payload, headers={
                        "Origin": origin, "Content-Type": "application/json"
                    })
                    with urlopen(req, timeout=5) as reply:
                        return json.load(reply)

                self.assertEqual(request(dashboard, "/api/config")["config"], launch_config.DEFAULT)
                self.assertFalse(launch_config.config_path().exists())
                launch_config.config_path().write_text("{")
                self.assertIn("warning", request(dashboard, "/api/config"))
                settings = {
                    "agent_source": "codex", "default_model": "my-model",
                    "smallest_model": "haiku-nano", "frontier_model": "opus-max",
                }
                with patch.object(resume_launch, "active_features", return_value=[
                    {"feature": "Demo", "model": "sonnet"}
                ]), patch.object(resume_launch, "spawn_terminal", return_value="launcher"):
                    before = request(review, "/api/resume-feature", {"feature": "Demo"})
                    self.assertEqual(before["result"]["model"], "sonnet")
                    launch_config.config_path().write_text(json.dumps({
                        "agent_source": "codex", "default_model": "luna",
                        "smallest_model": "luna", "frontier_model": None,
                    }))
                    saved = request(dashboard, "/api/config")["config"]
                    self.assertIsNone(saved["default_model"])
                    self.assertIsNone(saved["smallest_model"])
                    automatic = request(dashboard, "/api/resume-feature", {"feature": "Demo"})
                    self.assertEqual(automatic["result"]["command"], ["codex", "/resume-work Demo"])
                    self.assertEqual(request(dashboard, "/api/config", settings)["config"], settings)
                    for origin, route, body in (
                        (dashboard, "/api/resume-feature", {"feature": "Demo"}),
                        (review, "/api/resume-task?feature=Demo", {"feature": "Demo", "task_id": "T1"}),
                    ):
                        result = request(origin, route, body)["result"]
                        self.assertEqual(result["command"][:3], ["codex", "--model", "my-model"])
                with self.assertRaises(HTTPError) as error:
                    request(dashboard, "/api/config", dict(settings, agent_source="auto"))
                error.exception.close()
                self.assertEqual(error.exception.code, 400)
                with patch.object(Path, "replace", side_effect=PermissionError("read only")):
                    with self.assertRaises(HTTPError) as error:
                        request(dashboard, "/api/config", launch_config.DEFAULT)
                    error.exception.close()
                    self.assertEqual(error.exception.code, 500)
                self.assertEqual(request(dashboard, "/api/config")["config"], settings)
