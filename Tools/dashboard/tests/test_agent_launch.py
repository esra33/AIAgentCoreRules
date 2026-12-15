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
import dashboard_projects  # noqa: E402
import new_session  # noqa: E402
import sessions_view  # noqa: E402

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

ONE_PENDING_RETRO = """# Retrospective — Solo

## Proposed changes
| # | File | Change | Why |
| 1 | solo.py | tweak it | because |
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

    def write_session(self, folder, session_json, retro_md=RETRO_MD, root=None):
        session_dir = (root or self.repo_root) / 'GitIgnoreReports' / 'Sessions' / folder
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

        save({"agent_source": "codex", "default_model": "my-model", "smallest_model": None, "frontier_model": None})
        self.write_session("2026-01-01_0000_large-task_abc", {"agent": "claude", "project_dir": str(self.repo_root)})
        results = agent_launch.implement_all(self.repo_root, "2026-01-01_0000_large-task_abc", dry_run=True)
        self.assertEqual([r["n"] for r in results], [1])
        self.assertEqual(results[0]["command"][:3], ["codex", "--model", "my-model"])


class OpenProposalsAllTests(FixtureTestCase):
    def test_aggregates_pending_proposals_across_projects(self):
        other_root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, other_root, ignore_errors=True)
        dashboard_projects.write_roots([str(other_root)])
        self.write_session("2026-01-01_0000_large-task_a", {"project_dir": str(self.repo_root)})
        self.write_session("2026-01-02_0000_bug-fix_b", {"project_dir": str(other_root)},
                            retro_md=ONE_PENDING_RETRO, root=other_root)
        items = agent_launch.open_proposals_all(self.repo_root)
        self.assertEqual(sorted(item["file"] for item in items), ["foo.py", "solo.py"])
        self.assertTrue(all(item["status"] == "pending" for item in items))

    def test_folder_is_an_absolute_path_not_a_bare_name(self):
        session_dir = self.write_session("2026-01-01_0000_large-task_a", {"project_dir": str(self.repo_root)})
        items = agent_launch.open_proposals_all(self.repo_root)
        self.assertEqual(items[0]["folder"], str(session_dir))
        self.assertTrue(Path(items[0]["folder"]).is_dir())

    def test_not_capped_past_max_sessions(self):
        # A real 50-session cutoff is slow to seed; MAX_SESSIONS is patched down to exercise the
        # identical un-slicing logic (sessions_view.session_dirs() is never sliced here) without
        # creating 51 fixture directories.
        with mock.patch.object(sessions_view, "MAX_SESSIONS", 1):
            self.write_session("2026-01-01_0000_large-task_a", {"project_dir": str(self.repo_root)},
                                retro_md=ONE_PENDING_RETRO)
            self.write_session("2026-01-02_0000_large-task_b", {"project_dir": str(self.repo_root)},
                                retro_md=ONE_PENDING_RETRO)
            capped = sessions_view.session_dirs(self.repo_root)[:sessions_view.MAX_SESSIONS]
            items = agent_launch.open_proposals_all(self.repo_root)
            self.assertEqual(len(capped), 1)
            self.assertEqual(len(items), 2)

    def test_skips_sessions_without_a_retro_or_without_pending_proposals(self):
        (self.repo_root / 'GitIgnoreReports' / 'Sessions' / 'no-retro').mkdir(parents=True)
        self.write_session("2026-01-01_0000_large-task_done", {"project_dir": str(self.repo_root)},
                            retro_md="# Done\n\n## Proposed changes\n| # | File | Change | Why |\n"
                                      "| 1 | x.py | y | z |\n\n## Applied\n- #1 applied: x.py — y\n")
        self.assertEqual(agent_launch.open_proposals_all(self.repo_root), [])


class CompileMetaRetroTests(FixtureTestCase):
    def test_raises_when_nothing_is_open(self):
        with self.assertRaises(ValueError):
            agent_launch.compile_meta_retro(self.repo_root, dry_run=True)

    def test_dry_run_pins_the_cheap_model_regardless_of_saved_config(self):
        from launch_config import save

        save({"agent_source": "codex", "default_model": "my-model", "smallest_model": None, "frontier_model": None})
        self.write_session("2026-01-01_0000_large-task_a", {"agent": "claude", "project_dir": str(self.repo_root)})
        result = agent_launch.compile_meta_retro(self.repo_root, dry_run=True)
        # detect_agent() (not resolve_launch()) decides here: the repo has no CLAUDE.md/AGENTS.md
        # and no session context, so it falls back to "claude" + MODELS["claude"] ("haiku"),
        # ignoring the saved codex/"my-model" config entirely.
        self.assertEqual(result["agent"], "claude")
        self.assertEqual(result["model"], "haiku")
        self.assertEqual(result["count"], 1)
        self.assertTrue(result["run"].startswith("bash "))

    def test_prompt_names_dedupe_conflict_delegation_and_marking(self):
        self.write_session("2026-01-01_0000_large-task_a", {"project_dir": str(self.repo_root)})
        items = agent_launch.open_proposals_all(self.repo_root)
        prompt = agent_launch.compile_meta_retro_prompt("session_lifecycle.py", items)
        self.assertIn("merge near-duplicates", prompt)
        self.assertIn("flag", prompt)
        self.assertIn("subagent", prompt)
        self.assertIn("MetaRetroCompile.md", prompt)
        self.assertIn("do not re-invoke that process", prompt)
        self.assertIn("retro --folder", prompt)
        self.assertIn("foo.py", prompt)


if __name__ == "__main__":
    unittest.main()
