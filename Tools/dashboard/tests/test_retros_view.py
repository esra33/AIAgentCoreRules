"""retros_view.py against small synthetic fixture trees (never the real repo).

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

import retros_view  # noqa: E402

DONE_RETRO = """# Retrospective — Done one

## Proposed changes
| # | File | Change | Why |
| 1 | foo.py | tweak | because |

## Applied
- #1 applied: foo.py — tweaked
"""

PENDING_RETRO = """# Retrospective — Pending one

## Proposed changes
| # | File | Change | Why |
| 1 | bar.py | tweak | because |
| 2 | baz.py | tweak | because |

## Applied
- #1 applied: bar.py — tweaked
"""


class FixtureTestCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        # retro_rows() -> sessions_view.session_dirs() consults dashboard_projects' cross-project
        # registry -- isolate every test here from the real ~/.dashboard_config.
        self.config_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.config_dir, ignore_errors=True)
        patcher = mock.patch.dict('os.environ', {'DASHBOARD_CONFIG_DIR': str(self.config_dir)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_session(self, folder, title, retro_md=None):
        session_dir = self.root / 'GitIgnoreReports' / 'Sessions' / folder
        session_dir.mkdir(parents=True, exist_ok=True)
        (session_dir / 'session.json').write_text(json.dumps({"title": title}))
        if retro_md is not None:
            (session_dir / 'retro.md').write_text(retro_md)
        return session_dir


class RetroRowsTests(FixtureTestCase):
    def test_skips_sessions_without_a_retro(self):
        self.write_session('2026-01-01_0000_large-task_a', 'No retro yet')
        self.assertEqual(retros_view.retro_rows(self.root), [])

    def test_done_retro_has_no_pending(self):
        self.write_session('2026-01-01_0000_large-task_a', 'Done session', DONE_RETRO)
        rows = retros_view.retro_rows(self.root)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["pending"], 0)
        self.assertEqual(rows[0]["total"], 1)

    def test_pending_retro_counted(self):
        self.write_session('2026-01-01_0000_large-task_b', 'Pending session', PENDING_RETRO)
        rows = retros_view.retro_rows(self.root)
        self.assertEqual(rows[0]["pending"], 1)
        self.assertEqual(rows[0]["total"], 2)


class RenderHtmlTests(FixtureTestCase):
    def test_no_retros_message(self):
        html = retros_view.render_html(self.root)
        self.assertIn("No retros recorded yet", html)

    def test_compile_meta_retro_button_present_without_retros(self):
        html = retros_view.render_html(self.root)
        self.assertIn('onclick="compileMetaRetro(this)"', html)

    def test_compile_meta_retro_button_present_with_retros(self):
        self.write_session('2026-01-01_0000_large-task_b', 'Pending session', PENDING_RETRO)
        html = retros_view.render_html(self.root)
        self.assertIn('onclick="compileMetaRetro(this)"', html)

    def test_pending_shows_yellow_pill_and_link(self):
        self.write_session('2026-01-01_0000_large-task_b', 'Pending session', PENDING_RETRO)
        html = retros_view.render_html(self.root)
        self.assertIn('dash-pill ask', html)
        self.assertIn('/retro?folder=2026-01-01_0000_large-task_b', html)
        self.assertIn('target="_blank"', html)

    def test_done_shows_green_pill(self):
        self.write_session('2026-01-01_0000_large-task_a', 'Done session', DONE_RETRO)
        html = retros_view.render_html(self.root)
        self.assertIn('dash-pill ok', html)

    def test_master_detail_markup(self):
        self.write_session('2026-01-01_0000_large-task_a', 'Done session', DONE_RETRO)
        self.write_session('2026-01-02_0000_large-task_b', 'Pending session', PENDING_RETRO)
        html = retros_view.render_html(self.root)
        self.assertIn('id="retro-frame"', html)
        self.assertIn('class="retro-row active" data-folder="2026-01-02_0000_large-task_b"', html)
        self.assertIn('class="retro-row" data-folder="2026-01-01_0000_large-task_a"', html)
        # the iframe defaults to the most recent retro, matching the first (active) row
        self.assertIn('src="/retro?folder=2026-01-02_0000_large-task_b"', html)


if __name__ == "__main__":
    unittest.main()
