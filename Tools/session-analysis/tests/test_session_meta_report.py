"""Controlled T6 checks for Session Analysis ranking and Meta Review inputs."""

import datetime
import importlib.util
import pathlib
import tempfile
import unittest


MODULE = pathlib.Path(__file__).parents[1] / "session_meta_report.py"
spec = importlib.util.spec_from_file_location("session_meta_report", MODULE)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


class SessionAnalysisT6(unittest.TestCase):
    def test_cr38_equal_rank_groups_use_stable_name_tie_break(self):
        turns = [
            {"category": "Beta", "lane": "test", "work_type": "test", "feature": None, "feature_phase": None,
             "fresh": 10, "total": 20, "tools": 1, "verdict": "no verdict"},
            {"category": "Alpha", "lane": "test", "work_type": "test", "feature": None, "feature_phase": None,
             "fresh": 10, "total": 20, "tools": 1, "verdict": "no verdict"},
        ]
        def ranked(rows):
            return [g["name"] for g in report.worst([], rows)["categories"]]
        self.assertEqual(ranked(turns), ["Alpha", "Beta"])
        self.assertEqual(ranked(list(reversed(turns))), ["Alpha", "Beta"])

    def test_shuffled_retro_proposals_keep_id_and_disposition(self):
        # Controlled Meta Review proposals run through the producer's ordering function.
        proposals = [
            {"n": 3, "date": "2026-12-15", "session": "C", "area": "z.py", "change": "third",
             "status": "open", "evidence": "session-C"},
            {"n": 1, "date": "2026-12-15", "session": "A", "area": "a.py", "change": "first",
             "status": "skipped", "evidence": "session-A"},
            {"n": 2, "date": "2026-12-15", "session": "B", "area": "b.py", "change": "second",
             "status": "applied", "evidence": "session-B"},
        ]
        expected = [(1, "skipped", "session-A"), (2, "applied", "session-B"), (3, "open", "session-C")]
        def ordered(rows):
            return [(p["n"], p["status"], p["evidence"]) for p in report.sort_proposals(rows)]
        self.assertEqual(ordered(proposals), expected)
        self.assertEqual(ordered(list(reversed(proposals))), expected)

    def test_cr39_windows_exclude_out_of_window_and_missing_samples_stay_missing(self):
        sessions = [self.session("A", "2026-10-01T10:00:00", 100, [12, None, 18]),
                    self.session("B", "2026-10-04T10:00:00", None, [0, None]),
                    self.session("C", "2026-10-02T10:00:00", 40, [None])]
        kept = report.in_window(sessions, datetime.date(2026, 10, 2), datetime.date(2026, 10, 4))
        self.assertEqual([s["id"] for s in kept], ["B", "C"])
        # Exercise the real producer summary and HTML serialization. Zero is measured; absent
        # totals and samples remain unknown, with no fabricated trend between samples.
        result = {"turns": [], "proposals": [], "undecided": [], "improve": [], "worst": {},
                  "saved": {}, "turn_stats": {}, "session_stats": {}}
        html = report.render(kept, result, {"sessions": "fixture · window 2026-10-02 → 2026-10-04", "repos": []})
        self.assertIn('"tokens": null', html)
        self.assertIn('"started": "2026-10-04T10:00:00"', html)
        self.assertNotIn('"started": "2026-10-01T10:00:00"', html)
        self.assertIn("40 (1 of 2 sessions measured)", html)
        self.assertIn("Fresh-token breakdown unavailable", html)

    def test_cr39_sampled_fresh_and_recorded_total_have_distinct_windows(self):
        sessions = [self.session(str(day), f"2026-10-0{day}", 100, []) for day in range(1, 7)]
        turns = [{"date": "2026-10-06", "fresh": 12}]
        html = report.render(sessions, {"turns": turns}, {"sessions": "fixture", "repos": []})
        self.assertIn("Sessions: 6 (2026-10-01 to 2026-10-06)", html)
        self.assertIn("600 (6 of 6 sessions measured)", html)
        self.assertIn("2026-10-06 to 2026-10-06), 12 fresh tokens", html)
        self.assertIn("cannot establish a trend", html)

    def test_zero_and_unknown_are_distinct(self):
        self.assertEqual(report.stats([None, 0])["median"], 0)
        self.assertEqual(report.stats([None]), {"n": 0})
        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp) / "tokens"
            folder.mkdir()
            (folder / "token-usage-test.md").write_text(
                "## Highest-cost turns\n| Turn | fields |\n"
                "| T1 | x | 10 | 0 | 0 | x | x | x | Read | 1 |\n"
                "| T2 | x | 12 | — | 1 | x | x | x | Read | 1 |\n")
            rows = report.parse_turns(tmp)
            self.assertEqual([(t["turn"], t["fresh"]) for t in rows], [("T1", 0)])

    @staticmethod
    def session(sid, started, total, samples):
        return {"id": sid, "folder": sid, "lane": "other", "work_type": "other", "title": sid,
                "started": started, "ended": started, "tokens": total, "turn_count": len(samples),
                "subagents": None, "inaccuracies": 0, "iterations": 0, "end_session_run": False,
                "retro": None, "turns": [], "turn_samples": samples,
                "usage": {"subagent_fresh": [], "runs": {}, "failed_runs": {}, "skills": {},
                          "agents": 0, "loads": []}}


if __name__ == "__main__":
    unittest.main()
