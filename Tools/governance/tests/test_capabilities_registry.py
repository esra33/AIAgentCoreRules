"""Backlog 0002: wires Tools/setup/validate_capabilities.py's drift check into this directory's
own test entry point (python3 -m unittest discover -s Tools/governance/tests -p 'test_*.py'),
documented in Tools/governance/README.md -- there is no CI pipeline in this repo to hook into
instead. Runs against the live repo, not a fixture: this is the "did anyone add a Skill or Tool
without registering it" check, not a unit test of the validator's logic (see
Tools/setup/test_validate_capabilities.py for that)."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "setup"))
import validate_capabilities as vc  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]


class LiveCapabilitiesRegistryTests(unittest.TestCase):
    def test_every_skill_and_tool_script_has_a_registry_row(self):
        result = vc.check(REPO_ROOT)
        self.assertEqual(
            result["missing"], [],
            "Add a row to Tools/governance/capabilities.json for each path above "
            "(id, type, path, kind, human_judgment).",
        )
        self.assertEqual(
            result["stale"], [],
            "Remove or update the capabilities.json row for each path above -- "
            "the file it points to no longer exists.",
        )


if __name__ == "__main__":
    unittest.main()
