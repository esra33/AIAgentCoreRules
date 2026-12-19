import json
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
                self.assertIn('Bash-only references (heuristic) · 1.', output)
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

    def test_zero_estimate_unknown_cost_and_unconfirmed_reference_parity(self):
        missed = {'lookup': dict(tokens=0, count=1, examples=['literal <script>alert(1)</script>'],
                                round_trips=0)}
        state = dict(session_id='abc', started_at='today', inaccuracies=[], iterations=[],
                     tokens={'available': True, 'total_tokens': 12, 'turns': 1, 'subagents': 0,
                             'warning': 'healthy'},
                     breakdown={'missed': missed, 'error': 'Codex attribution unavailable'})
        original = json.dumps(state, sort_keys=True)
        loads = [{'file': 'Unconfirmed.md', 'via': 'Bash', 'at': 'now'}]
        with tempfile.TemporaryDirectory() as folder, patch.object(
                lifecycle, 'router_trace', return_value=([], loads, {})):
            lifecycle.render(folder, state, folder)
            md = (Path(folder) / 'metrics.md').read_text()
            html = (Path(folder) / 'metrics.html').read_text()
        self.assertEqual(json.dumps(state, sort_keys=True), original)
        for overview in (md.split('| Field')[0], html.split('<details')[0]):
            self.assertIn('Highest missed index cost (estimated) · lookup · 0 tokens lost', overview)
            self.assertIn('Reference unconfirmed. Verify Unconfirmed.md.', overview)
            self.assertIn('Router cost is unknown.', overview)
            self.assertIn('In progress · 12 tokens · 0 inaccuracies', overview)
        self.assertIn('| lookup | 1 | 0 | 0 |', md)
        self.assertIn('<td>lookup</td><td>1</td><td>0</td><td>0</td>', html)
        self.assertIn('literal &lt;script&gt;alert(1)&lt;/script&gt;', md)
        self.assertIn('literal &lt;script&gt;alert(1)&lt;/script&gt;', html)
        self.assertNotIn('<script>alert(1)</script>', html)

    def test_zero_missed_estimate_is_not_collapsed_as_no_observations(self):
        text = '\n'.join(lifecycle.missed_lines({'lookup': dict(tokens=0, count=1, examples=[], round_trips=0)}))
        self.assertIn('| lookup | 1 | 0 | 0 |', text)
        self.assertNotIn('none.', text)

    def test_empty_missed_records_still_report_none(self):
        self.assertIn('none.', '\n'.join(lifecycle.missed_lines({})))


class PilotEvidence(unittest.TestCase):
    """Exercise the lifecycle output contract without adding synthetic session fields."""

    def render(self, **fields):
        state = dict(session_id="session-1", started_at="today", inaccuracies=[], iterations=[],
                     transcript_path="/private/not-for-publication", **fields)
        with tempfile.TemporaryDirectory() as folder, patch.object(
                lifecycle, "router_trace", return_value=([], [], {})):
            lifecycle.render(folder, state, folder)
            reports = [(Path(folder) / ("metrics." + ext)).read_text() for ext in ("md", "html")]
        for output in reports:
            self.assertNotIn(state["transcript_path"], output)
        return reports

    def test_missing_total_is_distinct_from_measured_zero(self):
        for value, expected in [(None, "Tokens unavailable"), (0, "0 tokens")]:
            with self.subTest(value=value):
                for output in self.render(tokens=dict(available=True, total_tokens=value)):
                    self.assertIn(expected, output)

    def test_advisory_and_unknown_cost_stay_above_disclosures(self):
        md, html = self.render(tokens=dict(available=True, warning="advisory", total_tokens=120))
        for overview in [md.split("| Field")[0], html.split("<details")[0]]:
            self.assertLess(overview.index("advisory"), overview.index("120 tokens"))
            self.assertIn("Router cost is unknown", overview)

    def test_claude_fixture_labels_complete_breakdown_as_estimated(self):
        breakdown = dict(total=10, calls=2, categories={"Router": 4, "Other": 6},
                         standardized=4, savings={})
        md, html = self.render(agent="claude", ended_at="later", breakdown=breakdown,
                               tokens=dict(available=True, total_tokens=10))
        for output in (md, html):
            self.assertIn("Ended · 10 tokens · 0 inaccuracies", output)
            self.assertIn("Estimated basis · 10 tokens across 2 model calls", output)
            self.assertIn("Token breakdown (estimated)", output)
            self.assertIn("40.0%", output)
        self.assertIn("| Agent | claude |", md)
        self.assertIn("<td>Agent</td><td>claude</td>", html)

    def test_inconsistent_category_estimates_withhold_shares(self):
        breakdown = dict(total=10000, calls=2, categories={"A": 6000, "B": 5000},
                         standardized=6000, savings={})
        for output in self.render(breakdown=breakdown):
            self.assertIn("by 1,000", output)
            self.assertIn("withheld", output)
            self.assertNotIn("60.0%", output)
        breakdown["categories"]["B"] = 4000
        for output in self.render(breakdown=breakdown):
            self.assertIn("60.0%", output)
            self.assertNotIn("withheld", output)

    def test_cr41_supplied_excerpt_is_not_assigned_to_a_cause(self):
        turns = [(398689, 49505, 13), (314114, 20482, 7), (86721, 1473, 1)]
        total, fresh, calls = map(sum, zip(*turns))
        warning = lifecycle.coverage_warning(1036153, total)
        lines = ["# Supplied excerpt", warning, f"> {fresh:,} fresh · {calls} calls",
                 "## Turn totals", "| Turn | Total | Fresh | Calls |", "| --- | --- | --- | --- |"]
        lines.extend(f"| T{i} | {t:,} | {f:,} | {c} |" for i, (t, f, c) in enumerate(turns, 1))
        for output in ["\n".join(lines), lifecycle.report.metrics(lines)]:
            for value in ("799,524", "236,629", "22.8%", "71,460 fresh", "21 calls", "398,689"):
                self.assertIn(value, output)
            self.assertLess(output.index("236,629"), output.index("Turn totals"))
        self.assertIsNone(lifecycle.coverage_warning(None, 100))
        self.assertNotIn("%", lifecycle.coverage_warning(0, 100))

    def test_cr37_missing_result_and_cr40_failed_result_remain_distinct(self):
        for verdict, action in [("Incomplete", "Request missing P4"), ("Blocked", "Repair P4 and rerun")]:
            with self.subTest(verdict=verdict):
                lines = ["# Session E · fixture", f"> {verdict} · 7/8 · {action}",
                         "> 10,000 tokens · +25% · Read 60% · Router unknown",
                         "## Read", "4,000 + 2,000", "## P4",
                         "Expected empty list. Actual exception on empty input."
                         if verdict == "Blocked" else "No result reported."]
                html = lifecycle.report.metrics(lines)
                for overview in ["\n".join(lines[:3]), html.split("<details")[0]]:
                    for value in (verdict, action, "7/8", "10,000", "+25%", "60%", "Router unknown"):
                        self.assertIn(value, overview)
                self.assertIn('id="p4"', html)
                self.assertIn("4,000 + 2,000", html)
                self.assertIn(lines[-1], html)
