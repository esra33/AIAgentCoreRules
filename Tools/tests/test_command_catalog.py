"""The catalog, dispatcher and README expose the same public command map."""
import subprocess
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import command_catalog  # noqa: E402


class CommandCatalogTests(unittest.TestCase):
    def test_routes_targets_and_readme_match_help(self):
        subprocess.run([sys.executable, "-B", str(TOOLS / "command_catalog.py"), "verify"], check=True)
        help_text = subprocess.check_output(["bash", str(TOOLS / "tools.sh"), "-h"], text=True)
        readme = (TOOLS / "README.md").read_text()
        rows = "\n".join(command_catalog.rows())
        self.assertIn(rows, help_text)
        self.assertIn(rows, readme)
        for retired in ("unity", "unitysource", "cslint", "feature-state", "link-diagram-tasks",
                        "session-lifecycle", "session-support", "mermaid-preview", "doc-review",
                        "migrate-phase-reports", "backfill-diagrams"):
            self.assertNotIn(retired, rows)
        for domain, method, kind, target, *_ in command_catalog.ROUTES:
            route = subprocess.check_output([sys.executable, "-B", str(TOOLS / "command_catalog.py"),
                                             "route", method], text=True).strip()
            self.assertEqual(route, kind + "\t" + target)
        self.assertNotIn("<domain>", help_text)

    def test_flat_dispatch_accepts_feature_tracker_and_rejects_categories(self):
        result = subprocess.run(["bash", str(TOOLS / "tools.sh"), "feature-tracker", "list"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        help_text = subprocess.check_output(["bash", str(TOOLS / "tools.sh"),
                                             "feature-tracker", "-h"], text=True)
        for action in ("start", "stop", "status", "list"):
            self.assertIn(action, help_text)
        for arguments in (("features", "feature-state", "list"),
                          ("sessions", "session-support", "history"),
                          ("code", "unity", "index", "status"),
                          ("code", "code-graph", "status"),
                          ("documents", "feature-tracker", "list"),
                          ("project", "setup", "check"),
                          ("unitysource", "status"),
                          ("cslint", "-h"),
                          ("doc-review", "servers")):
            with self.subTest(arguments=arguments):
                result = subprocess.run(["bash", str(TOOLS / "tools.sh"), *arguments],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
