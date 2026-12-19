"""T9 report inspection and explicit decision persistence on isolated retro copies."""
import shutil
import tempfile
import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import retro_page  # noqa: E402


RETRO = """# Retrospective — Controlled fixture

## Outcome
Publication remains blocked until proposal 1 is addressed.

## Proposed changes
| # | File | Change | Why |
| 1 | parser.py | Handle empty input | P4 blocks publication |
| 2 | tokens.py | Count reads | Include cached inputs |
| 3 | log.py | Trace retries | Unneeded |

## Evidence
The parser suite failed on an empty list. Cause beyond the observed lookup is unknown.

## Follow-up
Rerun the parser suite after the repair.

## Applied
- #1 pending
- #2 applied: verified
- #3 skipped: duplicate
"""


class RetroReportingTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.source = self.folder / "retro.md"
        self.source.write_text(RETRO)

    def test_inspection_render_and_reopen_do_not_change_saved_decisions(self):
        before = self.source.read_text()
        first = Path(retro_page.render(str(self.source), "session_lifecycle.py"))
        html = first.read_text()
        self.assertIn("Publication remains blocked", html)
        self.assertIn('id="expand-all"', html)
        self.assertIn('id="collapse-all"', html)
        self.assertIn("Show open only", html)
        self.assertIn('<details class="report-detail"', html)
        self.assertIn('href="#s2"', html)
        self.assertIn('window.addEventListener("hashchange",openEvidenceTarget)', html)
        self.assertIn('href="#report-overview"', html)
        self.assertIn("hide-resolved", html)
        # Reopening is another read/render; the only persistent decision source is retro.md.
        second = Path(retro_page.render(str(self.source), "session_lifecycle.py"))
        self.assertTrue(second.is_file())
        self.assertEqual(self.source.read_text(), before)
        self.assertEqual([row["status"] for row in retro_page.statuses(self.source.read_text())],
                         ["pending", "applied", "skipped"])

    def test_only_explicit_mark_changes_the_saved_decision(self):
        inspected = Path(retro_page.render(str(self.source), "session_lifecycle.py"))
        self.assertTrue(inspected.is_file())
        changed = retro_page.mark(self.source.read_text(), 1, "applied", "empty input guard added")
        self.source.write_text(changed)
        self.assertEqual(retro_page.statuses(self.source.read_text())[0]["status"], "applied")
        self.assertEqual(retro_page.statuses(self.source.read_text())[0]["detail"], "empty input guard added")

    def test_metrics_evidence_link_or_unavailable_label(self):
        output = Path(retro_page.render(str(self.source), "session_lifecycle.py"))
        self.assertIn("Metrics evidence unavailable", output.read_text())
        self.assertNotIn('href="metrics.md"', output.read_text())
        (self.folder / "metrics.md").write_text("# Session metrics\n")
        output = Path(retro_page.render(str(self.source), "session_lifecycle.py"))
        self.assertIn('href="metrics.md"', output.read_text())
        self.assertNotIn("Metrics evidence unavailable", output.read_text())


class CostTests(unittest.TestCase):
    rows = ("1. **T2, 20,482 fresh / 314,114 total, 7 tool calls:** Review. **Necessary.**\n"
            "2. **T1, 49,505 fresh / 398,689 total, 13 tool calls:** Repair. **Necessary.**\n"
            "3. **T3, 1,473 fresh / 86,721 total, 1 tool call:** Test. **Necessary.**")

    def test_reported_gap_and_total_order(self):
        result = retro_page.cost_report("1,036,153 total tokens across 3 turns.\n" + self.rows)
        for value in ("236,629 tokens (22.8%)", "799,524 tokens", "71,460 fresh", "21"):
            self.assertIn(value, result)
        self.assertLess(result.index('id="cost-turn-t1"'), result.index('id="cost-turn-t2"'))
        self.assertEqual(result.count('class="cost-status necessary"'), 3)
        self.assertIn('Individual tools and their token costs are unavailable', result)

    def test_sample_and_overage(self):
        sample = retro_page.cost_report("1,036,153 total tokens across 17 turns.\n" + self.rows)
        self.assertIn("Only 3 of 17", sample)
        self.assertNotIn("unexplained", sample)
        over = retro_page.cost_report("0 tokens.\n" + self.rows)
        self.assertIn("exceed", over)
        self.assertNotIn("799,524 tokens (", over)

    def test_assessment_and_evidence_are_accessible(self):
        rows = ("1. **T1, 10 fresh / 20 total, 1 tool calls:** Useful work. **Necessary.**\n"
                "2. **T2, 5 fresh / 10 total, 2 tool calls:** Repeated reads. **Partly necessary** — narrow the reads.\n"
                "3. **T3, 1 fresh / 2 total, 1 tool calls:** Retry. **Avoidable** — reuse the result.")
        result = retro_page.cost_report("32 total tokens across 3 turns.\n" + rows)
        for label in ("Necessary", "Partly necessary", "Avoidable"):
            self.assertIn(">" + label + "</span>", result)
        self.assertIn("narrow the reads", result)
        self.assertIn('<summary id="cost-turn-t2">T2</summary>', result)

    def test_cost_calculation_links_to_source_rows(self):
        source = "1,036,153 total tokens across 3 turns.\n" + self.rows
        result = retro_page.cost_report(source)
        lead, evidence = result.split('<details class="cost-evidence">', 1)
        self.assertIn("236,629 tokens (22.8%)", lead)
        self.assertIn("The cause is unknown.", lead)
        self.assertTrue(all(value in source for value in ("1,036,153", "398,689", "314,114", "86,721")))
        self.assertIn("1,036,153 − 799,524 = 236,629 tokens.", evidence)
        self.assertIn("236,629 ÷ 1,036,153 × 100 = 22.8%", evidence)
        for turn in ("t1", "t2", "t3"):
            self.assertEqual(result.count(f'id="cost-turn-{turn}"'), 1)
            self.assertIn(f'href="#cost-turn-{turn}"', evidence)
        self.assertEqual(result.count('href="#cost-calculation"'), 3)

    def test_unrecognized_or_duplicate_records_keep_the_source(self):
        for text in ("Attribution unavailable.", self.rows + "\n" + self.rows,
                     "Estimated usage\n" + self.rows, self.rows + "\n4. **T4, unknown**"):
            self.assertEqual(retro_page.cost_report(text), retro_page.blocks(text))

    def test_visible_sections_without_disclosures(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "retro.md"
            source.write_text("## Corrections\nFix the parser.\n## Cost\n900,000 tokens.\n" + self.rows)
            page = Path(retro_page.render(str(source), "tool")).read_text()
            self.assertIn("<h2>Cost</h2>", page)
            self.assertIn("<h2>Corrections</h2>", page)
            self.assertIn('<table class="cost-table">', page)
            self.assertNotIn('<details class="report-detail"', page)
            self.assertNotIn('id="expand-all"', page)


if __name__ == "__main__":
    unittest.main()
