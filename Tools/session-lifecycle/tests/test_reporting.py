from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import session_lifecycle as lifecycle


class Metrics(unittest.TestCase):
    def test_same_ranked_evidence_in_both_outputs(self):
        missed = {k: dict(tokens=v, count=1, examples=[], round_trips=1)
                  for k, v in [('small', 42), ('large', 1100)]}
        state = dict(session_id='abc', started_at='today', inaccuracies=[], iterations=[],
                     breakdown=dict(missed=missed))
        loads = [dict(file=f, via=v, at='now') for f, v in
                 [('A', 'Bash → Read'), ('B', 'Bash'), ('C', 'Bash'), ('C', 'Read')]]
        with tempfile.TemporaryDirectory() as folder, patch.object(
                lifecycle, 'router_trace', return_value=([], loads, {})):
            lifecycle.render(folder, state, folder)
            for ext in ('md', 'html'):
                output = (Path(folder) / ('metrics.' + ext)).read_text()
                self.assertLess(output.index('large · 1,100'), output.index('Field'))
                self.assertIn('Bash-only references (heuristic) · 1. Verify B', output)
                self.assertIn('small', output)
                self.assertIn('42', output)

    def test_open_prefers_html(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(
                lifecycle, 'resolve', return_value=(folder, {})), patch.object(
                lifecycle.subprocess, 'run') as run:
            for ext in ('md', 'html'):
                path = Path(folder) / ('metrics.' + ext)
                path.touch()
                lifecycle.cmd_open(None)
                self.assertEqual(run.call_args.args[0][-1], str(path))

    def test_unavailable(self):
        lines = lifecycle.highlights({'inaccuracies': []}, [])
        self.assertIn('Tokens unavailable', lines[0])
        self.assertNotIn('Highest', str(lines))
