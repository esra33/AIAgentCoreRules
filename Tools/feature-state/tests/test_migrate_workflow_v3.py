from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from feature_state import WORKFLOWS, StateError, empty_state, load_state, phase_name, save_state, update_state
from migrate_workflow_v3 import BACKUP, PENDING, apply, plan, rollback


class WorkflowV3MigrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name) / "Example"
        self.directory.mkdir()

    def seed(self, phase, version=2, status="in_progress"):
        state = empty_state("Example", version)
        state.update(current_phase=WORKFLOWS[version][phase - 1], status=status,
                     checkpoint={"next": "Continue v2"}, step_status={"Step 1": "done"},
                     tdd_sections={"Objective": "approved"},
                     gates=[{"phase_completed": f"Phase {number}", "gate_confirmed_by": f"Engineer {number}"}
                            for number in range(1, phase)],
                     tasks=[{"id": "T1", "status": "todo"}],
                     artifact_roles={"tdd": "Example_TDD.md"})
        save_state(self.directory, state)
        return state

    def test_each_phase_retains_gate_approvals_and_artifacts(self):
        for number in range(1, 5):
            with self.subTest(phase=number):
                old = self.seed(number)
                state_path = self.directory / "state.json"
                original = state_path.read_bytes()
                preview = plan(self.directory)
                self.assertEqual(state_path.read_bytes(), original)
                self.assertEqual(preview["new_phase"], WORKFLOWS[3][0 if number < 3 else number - 1])
                result = apply(self.directory, preview["fingerprint"])
                self.assertEqual((self.directory / result["backup"] / "state.json").read_bytes(), original)
                new = load_state(self.directory)
                self.assertEqual(new["workflow_version"], 3)
                self.assertEqual(new["revision"], old["revision"] + 1)
                self.assertEqual(new["tasks"], old["tasks"])
                self.assertEqual(new["artifact_roles"], old["artifact_roles"])
                self.assertEqual(new["tdd_sections"], old["tdd_sections"])
                retained_gates = new["gates"][:len(old["gates"])]
                for prior, retained in zip(old["gates"], retained_gates, strict=True):
                    self.assertEqual(retained["gate_confirmed_by"], prior["gate_confirmed_by"])
                    self.assertEqual(retained["workflow_version"], 2)
                    self.assertEqual(retained.get("legacy_history", False), number < 3)
                backfilled_gates = new["gates"][len(old["gates"]):]
                if number < 3:
                    self.assertEqual(new["workflow_v3_migration"]["previous_checkpoint"], old["checkpoint"])
                    self.assertEqual(backfilled_gates, [])
                else:
                    self.assertEqual(new["checkpoint"], old["checkpoint"])
                    self.assertEqual([gate["phase_completed"] for gate in backfilled_gates],
                                     [f"Phase {n} — {phase_name(key)}" for n, key in enumerate(WORKFLOWS[3][:2], start=1)])
                    for gate in backfilled_gates:
                        self.assertTrue(gate["backfilled_v3_gate"])
                        self.assertEqual(gate["backfilled_from"], [prior["phase_completed"] for prior in old["gates"]])
                self.assertEqual(apply(self.directory, preview["fingerprint"])["status"], "already migrated")

    def test_migrated_design_can_approve_v3_discovery(self):
        self.seed(2)
        state = apply(self.directory, plan(self.directory)["fingerprint"])
        phase = state["new_phase"]
        (self.directory / "Discovery.md").write_text("Reviewed discovery findings")
        state = update_state(self.directory, "phase-report", {"phase": phase, "path": "Discovery.md"}, 1)
        state = update_state(self.directory, "gate", {
            "phase_completed": "Phase 1 — Intake and Discovery", "gate_confirmed_by": "Reviewer",
            "gdd_confirmed": True, "gdd_source": "GDD", "next_phase": WORKFLOWS[3][1]}, state["revision"])
        self.assertEqual([gate["gate_confirmed_by"] for gate in state["gates"]], ["Engineer 1", "Reviewer"])

    def test_stale_plan_and_unsupported_sources_are_refused(self):
        self.seed(2)
        preview = plan(self.directory)
        projection = self.directory / "Example_Progress.md"
        projection.write_text("Changed")
        with self.assertRaisesRegex(StateError, "inputs changed"):
            apply(self.directory, preview["fingerprint"])
        self.assertEqual(load_state(self.directory)["workflow_version"], 2)
        self.assertFalse((self.directory / BACKUP).exists())
        for version, status in ((1, "in_progress"), (2, "on_hold"), (2, "complete")):
            self.seed(1, version, status)
            with self.assertRaisesRegex(StateError, "active workflow-v2"):
                plan(self.directory)

    def test_rollback_recovers_an_interrupted_apply_without_prior_projection(self):
        old = self.seed(2)
        path = self.directory / "Example_Progress.md"
        path.unlink()
        preview = plan(self.directory)

        def interrupt(directory, state):
            save_state(directory, state)
            raise KeyboardInterrupt

        with patch("migrate_workflow_v3.save_state", side_effect=interrupt):
            with self.assertRaises(KeyboardInterrupt):
                apply(self.directory, preview["fingerprint"])
        self.assertTrue((self.directory / PENDING).exists())
        with self.assertRaisesRegex(StateError, "rollback"):
            plan(self.directory)
        with self.assertRaisesRegex(StateError, "rollback"):
            update_state(self.directory, "checkpoint", {}, 1)
        self.assertEqual(rollback(self.directory)["status"], "rolled back")
        self.assertEqual(load_state(self.directory), old)
        self.assertFalse(path.exists())
        self.assertFalse((self.directory / PENDING).exists())
