from datetime import datetime, timedelta
from pathlib import Path
from statistics import median
import unittest
import report


class Components(unittest.TestCase):
    def test_visibility_and_escaping(self):
        html = report.page('A&B', report.badge('<blocked>', 'deny'),
                           report.section('Why', report.table(['Key'], [['Value']])))
        self.assertLess(html.index('&lt;blocked&gt;'), html.index('<details'))
        for part in ('A&amp;B', '.dash-pill.deny', 'Expand all', 'Collapse all',
                     '<summary>Why', 'scope="col"', 'href="#top"', '@media print'):
            self.assertIn(part, html)
        self.assertNotIn('src=', html)

    def test_metrics_renders_data_as_text(self):
        html = report.metrics(['# X', '> <script>bad()', '| Field | Value |',
                               '| --- | --- |', '| ID | `a&b` |', '## Logs', '- <img>'])
        for part in ('&lt;script&gt;', '<code>a&amp;b</code>', '&lt;img&gt;', '<td>ID</td>'):
            self.assertIn(part, html)

    def test_metrics_keeps_metadata_collapsed_and_handles_empty_input(self):
        html = report.metrics(['# Session', '> Blocked · P4 · repair input', '| Field | Value |',
                               '| --- | --- |', '| Router | Unknown |', '## Evidence', '- expected empty'])
        self.assertIn('<header id="overview"><p>Blocked', html)
        self.assertLess(html.index('Blocked'), html.index('<details'))
        self.assertGreater(html.index('Router'), html.index('<details'))
        self.assertNotIn('Router', html.split('</header>', 1)[0])
        empty = report.metrics([])
        self.assertIn('No report data available', empty)
        self.assertNotIn('Passed', empty)

    def test_interpolated_values_are_escaped_and_unknown_bars_have_no_graph(self):
        html = report.table(['<img>'], [['<script>']])
        self.assertIn('&lt;img&gt;', html)
        self.assertIn('&lt;script&gt;', html)
        unknown = report.bar('Router', None, 100, 'evidence')
        self.assertIn('Router · Unknown', unknown)
        self.assertNotIn('style="width:', unknown)

    def test_bar_and_finding(self):
        self.assertIn('width:25.00%', report.bar('Costs', 1, 4, 'rows'))
        self.assertIn('est.', report.bar('Costs', 0, 0, 'rows', estimated=True))
        html = report.finding('Blocking', 'A&B', 'log', 'impact', '<fix>')
        for part in ('class="dash-pill deny">Blocking', 'A&amp;B', 'log', 'impact', '&lt;fix&gt;'):
            self.assertIn(part, html)

    def test_finding_priority_does_not_imply_review_severity(self):
        for priority in ('P1', 'P2', 'P3', 'P4'):
            with self.subTest(priority=priority):
                html = report.finding(priority, 'Investigate', 'log', 'impact', 'inspect input')
                self.assertIn(f'class="dash-pill neutral">{priority}</span>', html)
                self.assertNotIn('Blocking', html)
        html = report.finding('Should-fix', 'Investigate', 'log', 'impact', 'inspect input')
        self.assertIn('class="dash-pill ask">Should-fix</span>', html)

    def test_cr06_and_cr09_blocker_action_and_evidence_survive_closed_details(self):
        overview = (
            '<p>Blocked · 7/8 passed · P4 failed on empty input. '
            'Repair input handling and rerun the parser suite before publishing.</p>'
            '<a href="#p4">Inspect P4</a>'
        )
        evidence = report.table(["Input", "Expected", "Observed"],
                                [["Empty", "Empty list", "First-item lookup raised an exception"]])
        body = report.section("P4 · Parser suite", evidence + '<p>Add an empty-input guard.</p>', anchor="p4")
        html = report.page("Session E", overview, body)
        header = html.split('<header id="overview">', 1)[1].split('</header>', 1)[0]
        self.assertEqual(header, overview)
        self.assertEqual(html.count(' id="p4"'), 1)
        self.assertIn('<details class="dash-section"><summary id="p4">P4 · Parser suite', html)
        self.assertIn('<td>Empty</td><td>Empty list</td><td>First-item lookup raised an exception</td>', html)
        self.assertIn('Add an empty-input guard.', html)


RULES = (Path(__file__).resolve().parents[2] / "Rules" / "Reporting.md").read_text(encoding="utf-8")


class ViewSelection(unittest.TestCase):
    """Validate the published fixture independently of the rendering implementation."""

    @classmethod
    def setUpClass(cls):
        cls.runs = {}
        cls.medians = {}
        fixture = RULES.split("### One measurement set, five questions", 1)[1].split("###", 1)[0]
        for line in fixture.splitlines():
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if len(cells) == 8 and cells[0] in {"Read", "Build", "Test", "Save", "Log"}:
                name = cells[0]
                cls.runs[name] = list(map(int, cells[1:7]))
                cls.medians[name] = int(cells[7])

    def test_question_to_view_mapping(self):
        catalog = RULES.split("## Choose a view", 1)[1].split("###", 1)[0]
        choices = {row.split("|")[1].strip(): row.split("|")[2].casefold()
                   for row in catalog.splitlines() if row.startswith("| ") and "?" in row}
        self.assertEqual(len(choices), 16)
        for question, view in [
            ("What costs most?", "horizontal bars from zero"),
            ("How variable is it?", "histogram"),
            ("Where does it recur?", "heatmap"),
            ("Is it improving?", "shared-scale sparklines"),
            ("What exactly happened?", "expandable records"),
        ]:
            with self.subTest(question=question):
                self.assertIn(view, choices[question])

    def test_cr01_rank_cost(self):
        actual = {name: median(values) for name, values in self.runs.items()}
        self.assertEqual(actual, self.medians)
        self.assertEqual(list(actual.values()), [80, 50, 40, 20, 10])
        self.assertEqual(actual["Read"], 2 * actual["Test"])
        ranked = sorted(actual.items(), key=lambda row: -row[1])
        maximum = ranked[0][1]
        for (name, duration), width in zip(ranked, [100, 62.5, 50, 25, 12.5]):
            with self.subTest(operation=name):
                html = report.bar(f"{name} (ms)", duration, maximum, "")
                self.assertIn(f"<summary>{name} (ms) · {duration:g}", html)
                self.assertIn(f'aria-hidden="true" class="bar" style="width:{width:.2f}%"', html)

    def test_cr02_inspect_variability(self):
        values = [v for row in self.runs.values() for v in row]
        self.assertEqual(len(values), 30)
        counts = [sum(k <= v < k + 20 for v in values) for k in range(0, 100, 20)]
        self.assertEqual(sum(counts), len(values))
        self.assertIn("Counts are " + ", ".join(map(str, counts)), RULES)
        self.assertIn(f"median is {median(values):g} ms", RULES)
        self.assertIn(f"P90 is {sorted(values)[26]} ms", RULES)
        html = report.histogram("Duration", values, range(0, 101, 20), "ms")
        for i, count in enumerate(counts):
            closing = "]" if i == 4 else ")"
            self.assertIn(f"<td>[{i * 20}, {i * 20 + 20}{closing} ms</td><td>{count}</td>", html)
        self.assertIn("30 measured observations", html)
        self.assertIn("Median 40 ms · P90 (nearest rank) 79 ms", html)

    def test_cr03_find_recurrence(self):
        slow = [(name, i) for name, row in self.runs.items()
                for i, value in enumerate(row, 1) if value > 75]
        self.assertEqual(slow, [("Read", i) for i in range(2, 7)])
        html = report.heatmap(self.runs.items(), 75, "ms")
        self.assertIn("Threshold: &gt; 75 ms", html)
        self.assertEqual(html.count('<th scope="col">Run '), 6)
        self.assertEqual(html.count("<tbody><tr>") + html.count("</tr><tr>"), 5)
        self.assertEqual(html.count('class="heatmap-high"'), 5)
        self.assertIn('<td>Read</td><td>5/6</td>', html)
        for row in self.runs.values():
            for duration in row:
                self.assertIn(f">{duration} ms</span>", html)

    def test_cr04_compare_trends(self):
        self.assertEqual(self.runs["Read"], [70, 76, 79, 81, 84, 90])
        html = report.trend(self.runs.items(), "ms")
        self.assertIn("Shared scale: 0–90 ms", html)
        self.assertEqual(html.count("<polyline"), 5)
        self.assertEqual(html.count("<circle"), 30)
        exact = "".join(f"<td>{value} ms</td>" for value in self.runs["Read"])
        self.assertIn(f"</svg></td>{exact}", html)

    def test_cr05_look_up_a_record(self):
        self.assertEqual(self.runs["Read"][3], 81)
        self.assertIn("Read/R4", RULES)
        html = report.table(["Operation", "Run", "Duration", "Source ID"],
                            [["Read", 4, f'{self.runs["Read"][3]} ms', "Read/R4"]])
        self.assertIn("<tr><td>Read</td><td>4</td><td>81 ms</td><td>Read/R4</td></tr>", html)


class WorkedDecision(unittest.TestCase):
    """Contract checks on the published answer key, independent of agent execution."""

    def check_decision(self, situation, *expected):
        examples = RULES.split("### Worked decisions", 1)[1].split("###", 1)[0]
        rows = [row for row in examples.splitlines() if row.startswith("| " + situation)]
        self.assertEqual(len(rows), 1, situation)
        answer = rows[0].split("|")[2].casefold()
        for term in expected:
            self.assertIn(term.casefold(), answer)


class TriageAndExplanation(WorkedDecision):
    """Triage and explain."""

    def test_cr06_assess_health(self):
        self.check_decision('Parser 3/4', 'Blocked', '7/8', 'P4', 'rerun')

    def test_cr07_prioritize_exceptions(self):
        self.check_decision('147 passes', '147/150', '98%', 'blockers first', 'warning', 'one disclosure')

    def test_cr08_report_success(self):
        self.check_decision('All checks passed', '150/150', 'no action', 'omit')

    def test_cr09_explain_a_failure(self):
        self.check_decision('P4 expected', 'trace', 'first-item', 'guard')

    def test_cr10_avoid_unsupported_causes(self):
        self.check_decision('Cost and retries', 'cause unknown', 'retry records')

    def test_cr11_compare_alternatives(self):
        self.check_decision('A takes', 'choose A', '2k')


class ChangeAndComposition(WorkedDecision):
    """Measure change and composition."""

    def test_cr12_compare_sessions(self):
        self.check_decision('410,000', '−28,000', '6.8%', 'withhold judgment')

    def test_cr13_separate_direction_from_outcome(self):
        self.check_decision('Coverage 90%', '5 percentage points', 'breaches', 'omit')

    def test_cr14_show_composition(self):
        self.check_decision('Session E compared', '10,000', '60%', '30%', '10%', '4,000 and 2,000', 'unknown')

    def test_cr15_separate_estimates(self):
        self.check_decision('Measured 382k', '≈60k', '15.7%', 'measured spend at 382k')

    def test_cr16_detect_inconsistent_totals(self):
        self.check_decision('Parts sum', '1,000 discrepancy', 'withhold')

    def test_cr17_handle_missing_samples(self):
        self.check_decision('A measured', 'zero', 'gap', 'never join')

    def test_cr18_handle_empty_input(self):
        self.check_decision('No checks', 'verify', 'omit rate')


class PlanningAndNavigation(WorkedDecision):
    """Plan and navigate work."""

    def test_cr19_measure_progress(self):
        self.check_decision('12 of 15', '12/15', '80%', 'three outstanding')

    def test_cr20_handle_unknown_scope(self):
        self.check_decision('12 complete,', 'total unknown', 'omit')

    def test_cr21_order_actions(self):
        self.check_decision('Repair precedes', 'repair is ready', 'retest waits', 'release waits')

    def test_cr22_show_dependencies(self):
        self.check_decision('Parser failed', 'Parser → Publish', 'Renderer → Publish', 'Parser blocks')

    def test_cr23_detect_a_cycle(self):
        self.check_decision('Circular', 'A → B', 'B → A', 'withhold')

    def test_cr24_reconstruct_events(self):
        self.check_decision('Out-of-order', '09:00 E01 Start → 🔴 **09:12 UTC · E02 · Failed** → 09:14 E03 Retry')

    def test_cr24_ambiguous_local_time(self):
        self.check_decision('Fall-back', 'ambiguous without offsets')

    def test_cr24_explicit_offsets(self):
        self.check_decision('Fall-back', '−07:00', '−08:00', '10 minutes')
        failure = datetime.fromisoformat("2026-11-01T01:55:00-07:00")
        retry = datetime.fromisoformat("2026-11-01T01:05:00-08:00")
        self.assertEqual(retry - failure, timedelta(minutes=10))

    def test_cr25_show_ownership(self):
        self.check_decision('Two projects', 'owner', 'distinct links and IDs')

    def test_cr25_confirmed_replay(self):
        self.check_decision('Same ID', 'replay once')

    def test_cr25_conflicting_duplicate(self):
        self.check_decision('Same ID', 'conflicting duplicates', 'withhold')


class ReportIntegration(unittest.TestCase):
    """Integrate with existing reports. See the implementation report for integration cases."""


class DiscoveryAdditions(WorkedDecision):
    """Discovery additions."""

    def test_cr37_incomplete_checks(self):
        self.check_decision('Seven passes', 'request the missing', 'withhold success')

    def test_cr38_stable_ties(self):
        self.check_decision('Equal consequence', 'A before B', 'arrival order', 'evidence')

    def test_cost_excerpt_arithmetic(self):
        excerpt = RULES.split("### Reconcile a supplied cost excerpt", 1)[1].split("##", 1)[0]
        rows = [line.split("|")[2:5] for line in excerpt.splitlines()
                if line.startswith(("| T1 |", "| T2 |", "| T3 |"))]
        self.assertEqual(len(rows), 3)
        totals, fresh, calls = [[int(v.replace(",", "")) for v in column]
                                for column in zip(*rows)]
        self.assertEqual(totals, sorted(totals, reverse=True))
        gap = 1_036_153 - sum(totals)
        self.assertIn(f"{gap:,} tokens ({gap / 1_036_153:.1%}", RULES)
        self.assertIn(f"{sum(totals):,}, with {sum(fresh):,} fresh tokens and {sum(calls)} calls", RULES)


class StaticViews(unittest.TestCase):
    def test_cr02_histogram_explicit_bins_and_counts(self):
        values = [70,76,79,81,84,90,45,48,49,51,52,55,35,38,39,41,42,45,
                  15,18,19,21,22,25,5,8,9,11,12,15]
        html = report.histogram("Durations", values, [0,20,40,60,80,100], "ms")
        for expected in ("[0, 20)", "[20, 40)", "[80, 100]", "9", "6", "30 measured observations"):
            self.assertIn(expected, html)

    def test_cr03_heatmap_exact_cells_threshold(self):
        rows = [("Read", [70,76,79,81,84,90]), ("Build", [45,48,49,51,52,55])]
        html = report.heatmap(rows, 75, "ms")
        self.assertIn("&gt; 75 ms", html)
        self.assertIn('class="heatmap-high">76 ms', html)
        self.assertEqual(html.count('class="heatmap-high"'), 5)
        self.assertIn("90 ms", html)
        self.assertIn("5/6", html)

    def test_cr04_and_cr17_trend_uses_shared_domain_and_gaps(self):
        html = report.trend([("Read", [70,76,79,81,84,90]), ("Build", [45,48,49,51,52,55])], "ms")
        self.assertIn("Shared scale: 0–90 ms", html)
        self.assertIn("90 ms", html)
        gap = report.trend([("Run", [0, None, 20])], "ms")
        self.assertIn("Unknown (gap)", gap)
        self.assertIn("0 ms", gap)
        self.assertIn("20 ms", gap)
        self.assertEqual(gap.count("<circle"), 2)
        self.assertNotIn("<polyline", gap)

    def test_cr14_and_cr16_composition_reconciles_or_withholds(self):
        good = report.composition(10000, [("Read", 6000), ("Build", 3000), ("Verify", 1000)], "tokens")
        self.assertIn('class="composition-stack" aria-hidden="true"', good)
        self.assertRegex(good, r"Total: 10,?000 tokens")
        self.assertIn("<td>Read</td><td>6,000 tokens</td><td>60%</td>", good)
        self.assertIn("<td>Build</td><td>3,000 tokens</td><td>30%</td>", good)
        self.assertIn("<td>Verify</td><td>1,000 tokens</td><td>10%</td>", good)
        bad = report.composition(10000, [("Read", 6000), ("Build", 5000)], "tokens")
        self.assertIn("Discrepancy: +1000 tokens", bad)
        self.assertIn("<td>Read</td><td>6,000 tokens</td><td>—</td>", bad)
        self.assertIn("<td>Build</td><td>5,000 tokens</td><td>—</td>", bad)
        self.assertIn("graphic withheld", bad)
        self.assertNotIn("composition-stack", bad)

    def test_no_shares_from_zero_or_missing_parts(self):
        for total, count in [(0, 0), (5, None), (None, 4)]:
            html = report.composition(total, [("A&B", count)])
            self.assertNotIn("composition-stack", html)
            self.assertIn("A&amp;B", html)
            self.assertNotIn("A&amp;amp;B", html)

    def test_empty_and_variable_width_series(self):
        self.assertIn("No measured", report.histogram("Runs", [], [1, 2]))
        self.assertIn("No measured", report.trend([("A", [None])]))
        html = report.trend([("A", [1]), ("B", [-2, 0])])
        self.assertIn("Unknown (gap)", html)
        self.assertIn("Shared scale: -2–1", html)
        self.assertEqual(html.count("<polyline"), 1)

    def test_repeated_headings_have_distinct_targets(self):
        html = report.metrics(["# Run", "> Result", "## P4", "First", "## P4", "Retry"])
        self.assertIn('id="p4"', html)
        self.assertIn('id="p4-2"', html)
