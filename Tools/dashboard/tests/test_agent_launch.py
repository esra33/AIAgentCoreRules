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


class DetectAgentTests(FixtureTestCase):
    def test_claude_md_wins(self):
        (self.repo_root / 'CLAUDE.md').write_text("x")
        agent, model = agent_launch.detect_agent(self.repo_root, {"project_dir": str(self.repo_root)})
        self.assertEqual((agent, model), ("claude", "haiku"))

    def test_agents_md_means_codex(self):
        (self.repo_root / 'AGENTS.md').write_text("x")
        agent, model = agent_launch.detect_agent(self.repo_root, {"project_dir": str(self.repo_root)})
        self.assertEqual((agent, model), ("codex", "luna"))

    def test_no_marker_falls_back_to_session_agent(self):
        agent, model = agent_launch.detect_agent(self.repo_root, {"project_dir": str(self.repo_root), "agent": "codex"})
        self.assertEqual((agent, model), ("codex", "luna"))

    def test_no_marker_no_session_agent_defaults_claude(self):
        agent, model = agent_launch.detect_agent(self.repo_root, {"project_dir": str(self.repo_root)})
        self.assertEqual((agent, model), ("claude", "haiku"))


class BuildCommandTests(unittest.TestCase):
    def test_claude_command(self):
        self.assertEqual(agent_launch.build_command("claude", "haiku", "do it"),
                          ["claude", "--model", "haiku", "do it"])

    def test_codex_command(self):
        self.assertEqual(agent_launch.build_command("codex", "luna", "do it"),
                          ["codex", "exec", "--model", "luna", "do it"])


class ImplementProposalTests(FixtureTestCase):
    def test_implements_pending_proposal_dry_run(self):
        self.write_session("2026-01-01_0000_large-task_abc", {"agent": "claude", "project_dir": str(self.repo_root)})
        result = agent_launch.implement_proposal(self.repo_root, "2026-01-01_0000_large-task_abc", 1, dry_run=True)
        self.assertEqual(result["agent"], "claude")
        self.assertEqual(result["command"][:3], ["claude", "--model", "haiku"])
        self.assertIn("add a guard clause", result["command"][-1])
        self.assertTrue(result["run"].startswith("bash "))

    def test_rejects_already_applied_proposal(self):
        self.write_session("2026-01-01_0000_large-task_abc", {"agent": "claude", "project_dir": str(self.repo_root)})
        with self.assertRaises(ValueError):
            agent_launch.implement_proposal(self.repo_root, "2026-01-01_0000_large-task_abc", 2, dry_run=True)

    def test_implement_all_only_touches_pending(self):
        self.write_session("2026-01-01_0000_large-task_abc", {"agent": "claude", "project_dir": str(self.repo_root)})
        results = agent_launch.implement_all(self.repo_root, "2026-01-01_0000_large-task_abc", dry_run=True)
        self.assertEqual([r["n"] for r in results], [1])


class ResumeFeatureTests(FixtureTestCase):
    def patch_features(self, features):
        patcher = mock.patch.object(agent_launch.sessions_view, "active_features", return_value=features)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_resumes_known_feature_with_its_recommended_model(self):
        self.patch_features([{"feature": "FooBar", "model": "sonnet"}])
        result = agent_launch.resume_feature(self.repo_root, "FooBar", dry_run=True)
        self.assertEqual(result["agent"], "claude")
        self.assertEqual(result["command"], ["claude", "--model", "sonnet", "/resume-work FooBar"])
        self.assertTrue(result["run"].startswith("bash "))

    def test_falls_back_to_generic_model_when_feature_has_none(self):
        self.patch_features([{"feature": "FooBar", "model": None}])
        result = agent_launch.resume_feature(self.repo_root, "FooBar", dry_run=True)
        self.assertEqual(result["command"], ["claude", "--model", "haiku", "/resume-work FooBar"])

    def test_detects_codex_from_agents_md(self):
        (self.repo_root / "AGENTS.md").write_text("x")
        self.patch_features([{"feature": "FooBar", "model": "luna-pro"}])
        result = agent_launch.resume_feature(self.repo_root, "FooBar", dry_run=True)
        self.assertEqual(result["agent"], "codex")
        self.assertEqual(result["command"], ["codex", "exec", "--model", "luna-pro", "/resume-work FooBar"])

    def test_rejects_unknown_feature(self):
        self.patch_features([{"feature": "Other", "model": "sonnet"}])
        with self.assertRaises(ValueError):
            agent_launch.resume_feature(self.repo_root, "FooBar", dry_run=True)


if __name__ == "__main__":
    unittest.main()
