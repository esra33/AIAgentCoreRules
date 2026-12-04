"""Implement/Implement-all buttons retro_page.py renders into retro.html, and the bare-file
clipboard-copy fallback they carry (detect_agent_for_copy / implement_copy_command).

    python3 -m unittest discover -s Tools/session-lifecycle/tests -p 'test_*.py'
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import retro_page  # noqa: E402

RETRO = """# Retro

## Proposed changes
| # | File | Change | Why |
| 1 | foo.py | add a guard clause | avoid a crash |
| 2 | bar.py | rename a var | clarity |

## Applied
- #2 applied: bar.py — renamed
"""


class FixtureTestCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)

    def write_session(self, data):
        with open(os.path.join(self.folder, "session.json"), "w") as handle:
            json.dump(data, handle)


class DetectAgentForCopyTests(FixtureTestCase):
    def test_claude_md_at_project_dir_wins(self):
        project = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, project, ignore_errors=True)
        open(os.path.join(project, "CLAUDE.md"), "w").close()
        self.write_session({"project_dir": project})
        self.assertEqual(retro_page.detect_agent_for_copy(self.folder), ("claude", "haiku"))

    def test_agents_md_at_project_dir_means_codex(self):
        project = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, project, ignore_errors=True)
        open(os.path.join(project, "AGENTS.md"), "w").close()
        self.write_session({"project_dir": project})
        self.assertEqual(retro_page.detect_agent_for_copy(self.folder), ("codex", "luna"))

    def test_no_marker_falls_back_to_session_agent(self):
        self.write_session({"project_dir": self.folder, "agent": "codex"})
        self.assertEqual(retro_page.detect_agent_for_copy(self.folder), ("codex", "luna"))

    def test_no_session_json_defaults_claude(self):
        self.assertEqual(retro_page.detect_agent_for_copy(self.folder), ("claude", "haiku"))


class ProposalCardsImplementTests(FixtureTestCase):
    def test_pending_card_has_implement_button_with_fallback(self):
        self.write_session({"agent": "claude"})
        items = retro_page.statuses(RETRO)
        html = retro_page.proposal_cards(items, "session_lifecycle.py", self.folder)
        self.assertIn('class="implement" data-n="1"', html)
        self.assertIn('claude --model haiku', html)
        self.assertNotIn('data-n="2"', html)   # #2 is already applied: no Implement button

    def test_implement_all_button_present_when_pending(self):
        self.write_session({"agent": "claude"})
        items = retro_page.statuses(RETRO)
        html = retro_page.proposal_cards(items, "session_lifecycle.py", self.folder)
        self.assertIn('class="implement-all"', html)
        self.assertIn('Implement all (1 open)', html)

    def test_no_implement_all_button_when_nothing_pending(self):
        done_retro = RETRO.replace("- #2 applied: bar.py — renamed", "- #1 applied: foo.py — done\n- #2 applied: bar.py — renamed")
        items = retro_page.statuses(done_retro)
        html = retro_page.proposal_cards(items, "session_lifecycle.py", self.folder)
        self.assertNotIn('implement-all', html)

    def test_data_folder_is_basename_not_full_path(self):
        items = retro_page.statuses(RETRO)
        html = retro_page.proposal_cards(items, "session_lifecycle.py", self.folder)
        self.assertIn('data-folder="%s"' % os.path.basename(self.folder), html)
        self.assertNotIn('data-folder="%s"' % self.folder, html)


if __name__ == "__main__":
    unittest.main()
