import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "doc-review"))
from feature_state import StateError, empty_state, load_state, save_state, update_state
from migrate_workflow_v2 import PHASE_MAP, apply, plan, rollback
from progress_view import build_model


class WorkflowV2Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name) / "Feature"
        self.directory.mkdir()

    def test_four_gates_and_optional_sections(self):
        state = empty_state(self.directory.name, 2)
        save_state(self.directory, state)
        self.assertEqual(state["workflow_version"], 2)
        with self.assertRaises(StateError):
            update_state(self.directory, "checkpoint", {"tdd_sections": {"CS Strategy": "not_applicable"}}, state["revision"])
        state = update_state(self.directory, "checkpoint", {"tdd_sections": {"CS Strategy": "not_applicable"},
                              "optional_section_reasons": {"CS Strategy": "No gifting"}}, state["revision"])
        self.assertIn("No gifting", (self.directory / "Feature_Progress.md").read_text())
        for number, current, next_phase in ((1, "1_intake", "2_discovery_design"),
                                            (2, "2_discovery_design", "3_implementation"),
                                            (3, "3_implementation", "4_verification_learning"),
                                            (4, "4_verification_learning", None)):
            self.assertEqual(state["current_phase"], current)
            if number > 1:
                state = update_state(self.directory, "phase-report", {"phase": current, "path": f"Feature_{number}.md"}, state["revision"])
            payload = {"phase_completed": f"Phase {number} — Approved", "gate_confirmed_by": "Engineer"}
            if next_phase:
                payload["next_phase"] = next_phase
            state = update_state(self.directory, "gate", payload, state["revision"])
        self.assertEqual(state["status"], "complete")
        model = build_model(self.directory / "Feature_Progress.md")
        self.assertEqual([phase["key"] for phase in model["phases"]],
                         ["1_intake", "2_discovery_design", "3_implementation", "4_verification_learning"])
        sections = [section for step in model["phases"][0]["steps"] for section in step["sections"]]
        skipped = next(section for section in sections if section["title"] == "CS Strategy")
        self.assertEqual((skipped["state"], skipped["skip_reason"]), ("skipped", "No gifting"))

    def test_integration_checklist_in_implementation(self):
        state = empty_state(self.directory.name, 2)
        save_state(self.directory, state)
        state = update_state(self.directory, "gate", {"phase_completed": "Phase 1", "gate_confirmed_by": "Engineer", "next_phase": "2_discovery_design"}, state["revision"])
        state = update_state(self.directory, "phase-report", {"phase": "2_discovery_design", "path": "Feature_Design.md"}, state["revision"])
        state = update_state(self.directory, "gate", {"phase_completed": "Phase 2", "gate_confirmed_by": "Engineer", "next_phase": "3_implementation"}, state["revision"])
        state = update_state(self.directory, "integration-checklist", {"items": [{"id": "I1", "title": "Compile", "status": "done", "notes": "Build log"}]}, state["revision"])
        self.assertEqual(state["integration_checklist"][0]["status"], "done")

    def test_legacy_sequence_still_works(self):
        state = empty_state("Feature", 1)
        save_state(self.directory, state)
        for number, current, next_phase in ((1, "1_intake", "2_discovery"), (2, "2_discovery", "3_design")):
            if number > 1:
                state = update_state(self.directory, "phase-report", {"phase": current, "path": "Feature_Discovery.md"}, state["revision"])
            state = update_state(self.directory, "gate", {"phase_completed": f"Phase {number}", "gate_confirmed_by": "Engineer", "next_phase": next_phase}, state["revision"])
        self.assertEqual(state["current_phase"], "3_design")


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name) / "Feature"
        self.directory.mkdir()
        (self.directory / "Feature_TDD.md").write_text("## Development plan\n| # | Use Cases |\n")
        (self.directory / "Feature_TaskList.md").write_text("| # | Use Cases |\n")
        (self.directory / "Feature_UseCases.md").write_text("## Category A\n| ID | Inputs | Action | Expected Outcome | Test Class |\n")

    def seed(self, old_phase):
        state = empty_state("Feature", 1)
        state["current_phase"] = old_phase
        state["gates"] = [{"phase_completed": "Phase 1 — Intake", "gate_confirmed_by": "Engineer"}]
        state["sessions"] = ["session-12345678"]
        state["pull_requests"] = {"V0": [7]}
        state["tasks"] = [{"id": "T1", "title": "Old task", "status": "done"}]
        save_state(self.directory, state)

    def test_intake_without_downstream_documents_migrates(self):
        for suffix in ("TDD", "TaskList", "UseCases"):
            (self.directory / f"Feature_{suffix}.md").unlink()
        state = empty_state("Feature", 1)
        save_state(self.directory, state)
        report = plan(self.directory)
        self.assertEqual(report["unresolved_items"], [])
        self.assertEqual(report["new_phase"], "1_intake")
        result = apply(self.directory, report["fingerprint"])
        self.assertEqual(result["status"], "migrated")
        self.assertEqual(load_state(self.directory)["workflow_version"], 2)

    def test_all_phase_mappings_preserve_history_and_repeat(self):
        for old, new in PHASE_MAP.items():
            with self.subTest(old=old), tempfile.TemporaryDirectory() as root:
                directory = Path(root) / "Feature"
                directory.mkdir()
                for suffix in ("TDD", "TaskList", "UseCases"):
                    (directory / f"Feature_{suffix}.md").write_bytes((self.directory / f"Feature_{suffix}.md").read_bytes())
                state = empty_state("Feature", 1)
                state["current_phase"] = old
                state["gates"] = [{"phase_completed": "Phase 1 — Intake", "gate_confirmed_by": "Engineer"}]
                state["sessions"] = ["session-12345678"]
                state["pull_requests"] = {"V0": [7]}
                state["tasks"] = [{"id": "T1", "title": "Old task", "status": "done"}]
                save_state(directory, state)
                report = plan(directory)
                self.assertEqual(report["new_phase"], new)
                self.assertFalse(report["unresolved_items"])
                result = apply(directory, report["fingerprint"])
                self.assertEqual(result["status"], "migrated")
                migrated = load_state(directory)
                self.assertEqual(migrated["gates"][0]["gate_confirmed_by"], "Engineer")
                self.assertTrue(migrated["gates"][0]["legacy_history"])
                self.assertEqual(migrated["sessions"], state["sessions"])
                self.assertEqual(migrated["pull_requests"], state["pull_requests"])
                self.assertEqual(migrated["tasks"], state["tasks"])
                self.assertIn("Related Use Case", (directory / "Feature_TDD.md").read_text())
                self.assertEqual(plan(directory)["status"], "already migrated")

    def test_stale_fingerprint_and_closed_rejected(self):
        self.seed("2_discovery")
        report = plan(self.directory)
        (self.directory / "Feature_UseCases.md").write_text("## Category A\n| ID | Inputs | Action | Expected Outcome | Test Class |\nNew\n")
        with self.assertRaises(StateError):
            apply(self.directory, report["fingerprint"])
        self.assertEqual(load_state(self.directory)["workflow_version"], 1)
        state = load_state(self.directory)
        state["status"] = "complete"
        save_state(self.directory, state)
        with self.assertRaises(StateError):
            plan(self.directory)

    def test_ambiguous_conversion_blocks_apply(self):
        self.seed("3_design")
        (self.directory / "Feature_UseCases.md").write_text("Unknown scenarios\n")
        report = plan(self.directory)
        self.assertTrue(report["unresolved_items"])
        with self.assertRaises(StateError):
            apply(self.directory, report["fingerprint"])
        self.assertFalse((self.directory / "workflow-v1-backup").exists())

    def test_force_preserves_unresolved_items_and_history(self):
        self.seed("4_implementation")
        (self.directory / "Feature_UseCases.md").write_text("Unknown scenarios\n")
        report = plan(self.directory)
        self.assertTrue(report["unresolved_items"])
        result = apply(self.directory, report["fingerprint"], force=True)
        self.assertEqual(result["status"], "migrated")
        migrated = load_state(self.directory)
        self.assertEqual(migrated["workflow_version"], 2)
        self.assertEqual(migrated["current_phase"], "3_implementation")
        self.assertEqual(migrated["workflow_migration"]["unresolved_items"], report["unresolved_items"])
        self.assertEqual(migrated["gates"][0]["gate_confirmed_by"], "Engineer")
        self.assertTrue(migrated["gates"][0]["legacy_history"])

    def test_failed_write_restores_state_documents_and_projection(self):
        self.seed("4_implementation")
        report = plan(self.directory)
        before = {name: (self.directory / name).read_bytes() for name in report["document_edits"]}
        import migrate_workflow_v2
        original_write = migrate_workflow_v2.atomic_write
        failed = False

        def interrupt(path, content):
            nonlocal failed
            if Path(path).name == "Feature_Progress.md" and not failed:
                failed = True
                raise OSError("simulated interrupted write")
            return original_write(path, content)

        with mock.patch.object(migrate_workflow_v2, "atomic_write", side_effect=interrupt):
            with self.assertRaises(OSError):
                apply(self.directory, report["fingerprint"])
        for name, content in before.items():
            self.assertEqual((self.directory / name).read_bytes(), content)
        self.assertEqual(load_state(self.directory)["workflow_version"], 1)

    def test_rollback_restores_interrupted_apply(self):
        self.seed("5_unit_tests")
        report = plan(self.directory)
        backup = self.directory / "workflow-v1-backup"
        backup.mkdir()
        for name in report["document_edits"]:
            (backup / name).write_bytes((self.directory / name).read_bytes())
        (self.directory / ".workflow-v2-pending").write_text(report["fingerprint"])
        (self.directory / "Feature_TDD.md").write_text("half-written")
        result = rollback(self.directory)
        self.assertEqual(result["status"], "rolled back")
        self.assertEqual(plan(self.directory)["fingerprint"], report["fingerprint"])


if __name__ == "__main__":
    unittest.main()
