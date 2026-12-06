"""agent_launch.py against small synthetic fixture trees (never the real repo or home dir).

    python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOL_DIR = Path(__file__).resolve().parents[1]
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import agent_launch  # noqa: E402
import new_session  # noqa: E402

RETRO_MD = """# Retrospective — Example

## Outcome
All good.

## Proposed changes
| # | File | Change | Why |
| 1 | foo.py | add a guard clause | avoid a crash |
| 2 | bar.py | rename a var | clarity |

## Applied
- #2 applied: bar.py — renamed
"""


class FixtureTestCase(unittest.TestCase):
    def setUp(self):
        self.repo_root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo_root, ignore_errors=True)
        self.launch_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.launch_dir, ignore_errors=True)
        patcher = mock.patch.object(new_session, "LAUNCH_DIR", str(self.launch_dir))
        patcher.start()
        self.addCleanup(patcher.stop)
        # agent_launch.session_folder() consults dashboard_projects' cross-project registry --
        # isolate every test here from the real ~/.dashboard_config (see dashboard_projects.py).
        self.config_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.config_dir, ignore_errors=True)
        config_patcher = mock.patch.dict('os.environ', {'DASHBOARD_CONFIG_DIR': str(self.config_dir)})
        config_patcher.start()
        self.addCleanup(config_patcher.stop)

    def write_session(self, folder, session_json, retro_md=RETRO_MD):
        session_dir = self.repo_root / 'GitIgnoreReports' / 'Sessions' / folder
        session_dir.mkdir(parents=True, exist_ok=True)
        (session_dir / 'session.json').write_text(json.dumps(session_json))
        (session_dir / 'retro.md').write_text(retro_md)
        return session_dir


class SessionFolderTests(FixtureTestCase):
    def test_rejects_bad_characters(self):
        self.assertIsNone(agent_launch.session_folder(self.repo_root, "../../etc"))
        self.assertIsNone(agent_launch.session_folder(self.repo_root, "a/b"))

    def test_rejects_unknown_folder(self):
        self.assertIsNone(agent_launch.session_folder(self.repo_root, "nope"))

    def test_accepts_real_folder(self):
        self.write_session("2026-01-01_0000_large-task_abc", {"agent": "claude"})
        path = agent_launch.session_folder(self.repo_root, "2026-01-01_0000_large-task_abc")
        self.assertIsNotNone(path)
        self.assertTrue(path.is_dir())


class ImplementProposalTests(FixtureTestCase):
    def test_implements_pending_proposal_dry_run(self):
        self.write_session("2026-01-01_0000_large-task_abc", {"agent": "claude", "project_dir": str(self.repo_root)})
        result = agent_launch.implement_proposal(self.repo_root, "2026-01-01_0000_large-task_abc", 1, dry_run=True)
        self.assertEqual(result["agent"], "claude")
        self.assertEqual(result["command"][:3], ["claude", "--model", "haiku"])
        self.assertIn("add a guard clause", result["command"][-1])
        self.assertTrue(result["run"].startswith("bash "))

    def test_codex_retro_uses_cli_default_model(self):
        folder = "2026-01-01_0000_large-task_abc"
        self.write_session(folder, {"agent": "codex", "project_dir": str(self.repo_root)})
        result = agent_launch.implement_proposal(self.repo_root, folder, 1, dry_run=True)
        self.assertEqual(result["command"][0], "codex")
        self.assertEqual(len(result["command"]), 2)
        self.assertNotIn("--model", result["command"])

    def test_rejects_already_applied_proposal(self):
        self.write_session("2026-01-01_0000_large-task_abc", {"agent": "claude", "project_dir": str(self.repo_root)})
        with self.assertRaises(ValueError):
            agent_launch.implement_proposal(self.repo_root, "2026-01-01_0000_large-task_abc", 2, dry_run=True)

    def test_implement_all_only_touches_pending_and_uses_saved_model(self):
        from launch_config import save

        save({"agent_source": "codex", "default_model": "my-model"})
        self.write_session("2026-01-01_0000_large-task_abc", {"agent": "claude", "project_dir": str(self.repo_root)})
        results = agent_launch.implement_all(self.repo_root, "2026-01-01_0000_large-task_abc", dry_run=True)
        self.assertEqual([r["n"] for r in results], [1])
        self.assertEqual(results[0]["command"][:3], ["codex", "--model", "my-model"])


if __name__ == "__main__":
    unittest.main()
