"""Run: python3 -m unittest discover -s Tools/feature-state/tests -p 'test_*.py'."""
import concurrent.futures
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from feature_state import StateError, create_state, load_state, update_state
from legacy_migration import _import_artifacts, migrate_feature, parse_legacy_yaml


class FeatureStateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name) / "Feature"
        self.directory.mkdir()

    def test_diagram_task_activity_follows_implementation_and_review(self):
        state = create_state(self.directory)
        state["workflow_version"] = 1
        state["current_phase"] = "4_implementation"
        (self.directory / "state.json").write_text(json.dumps(state))

        def update(operation, payload):
            return update_state(self.directory, operation, payload, load_state(self.directory)["revision"])

        update("task", {"id": "T1", "status": "todo"})
        for mapping in ({"flow_diagram": ["Engine"]},
                        {"concrete_class_diagram": ["Engine", "Engine"]},
                        {"concrete_class_diagram": [" "]}):
            with self.assertRaises(StateError):
                update("task", {"id": "T1", "status": "partial", "diagram_nodes": mapping})
        mapping = {"concrete_class_diagram": ["Engine"]}
        task = {"id": "T1", "status": "partial", "implementation_active": True}
        update("task", dict(task, diagram_nodes=mapping))
        reviewing = update("batch", {"task_id": "T1", "value": {"open_pr": 42}})
        self.assertFalse(reviewing["tasks"][0]["implementation_active"])
        with self.assertRaises(StateError):
            update("task", task)
        merged = update("batch", {"task_id": "T1", "value": {"merged": 1, "open_pr": None}})
        self.assertFalse(merged["tasks"][0]["implementation_active"])
        update("task", task)
        done = update("task", {"id": "T1", "status": "done"})["tasks"][0]
        self.assertFalse(done["implementation_active"])
        self.assertEqual(done["diagram_nodes"], mapping)

    def test_stale_updates_leave_state_and_projection_unchanged(self):
        create_state(self.directory)
        update_state(self.directory, "checkpoint", {"checkpoint": {"next": "Review"}}, 1)
        projection = (self.directory / "Feature_Progress.md").read_text()
        with self.assertRaises(StateError):
            update_state(self.directory, "checkpoint", {"checkpoint": {"next": "Lost update"}}, 1)
        self.assertEqual(load_state(self.directory)["checkpoint"]["next"], "Review")
        self.assertEqual((self.directory / "Feature_Progress.md").read_text(), projection)

    def test_concurrent_writers_exactly_one_commits_same_revision(self):
        create_state(self.directory)
        def write(number):
            try:
                update_state(self.directory, "pr", {"phase": "V0", "number": number}, 1)
                return True
            except StateError:
                return False
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(write, range(1, 9)))
        self.assertEqual(sum(outcomes), 1)
        self.assertEqual(load_state(self.directory)["revision"], 2)
        self.assertEqual(len(load_state(self.directory)["pull_requests"]["V0"]), 1)

    def test_complete_is_final_and_gate_requires_confirmation(self):
        create_state(self.directory)
        with self.assertRaises(StateError):
            update_state(self.directory, "gate", {"phase_completed": "Phase 1"}, 1)
        update_state(self.directory, "close", {"status": "complete", "reason": "Engineer approved"}, 1)
        with self.assertRaises(StateError):
            update_state(self.directory, "reopen", {}, 2)

    def test_gate_rejects_wrong_phase_and_skipped_next_phase(self):
        state = create_state(self.directory)
        state.update(workflow_version=1, current_phase="1_intake")
        (self.directory / "state.json").write_text(json.dumps(state))
        for payload in ({"phase_completed": "Phase 2", "gate_confirmed_by": "Engineer", "next_phase": "3_design"},
                        {"phase_completed": "Phase 1", "gate_confirmed_by": "Engineer", "next_phase": "4_implementation"}):
            with self.assertRaises(StateError):
                update_state(self.directory, "gate", payload, 1)
        state = update_state(self.directory, "gate", {"phase_completed": "Phase 1", "gate_confirmed_by": "Engineer", "next_phase": "2_discovery"}, 1)
        self.assertEqual(state["current_phase"], "2_discovery")
        self.assertEqual(len(state["gates"]), 1)

    def test_phase8_report_required_and_confirmation_preserved(self):
        state = create_state(self.directory)
        state["workflow_version"] = 1
        state["current_phase"] = "8_retrospective"
        (self.directory / "state.json").write_text(json.dumps(state))
        payload = {"phase_completed": "Phase 8 — Retrospective", "gate_confirmed_by": "Engineer"}
        with self.assertRaises(StateError):
            update_state(self.directory, "gate", payload, state["revision"])
        state = update_state(self.directory, "phase-report", {"phase": "8_retrospective", "path": "Feature_Retrospective.md"}, state["revision"])
        self.assertIn("Feature_Retrospective.md", state["artifacts"])
        with self.assertRaises(StateError):
            update_state(self.directory, "gate", {"phase_completed": "Phase 8"}, state["revision"])
        state = update_state(self.directory, "gate", payload, state["revision"])
        self.assertEqual(state["status"], "complete")

    def test_older_completed_feature_without_report_still_loads(self):
        state = create_state(self.directory)
        state["workflow_version"] = 1
        state.update(current_phase="8_retrospective", status="complete")
        (self.directory / "state.json").write_text(json.dumps(state))
        self.assertEqual(load_state(self.directory)["status"], "complete")

    def phase6(self):
        state = create_state(self.directory)
        state["workflow_version"] = 1
        state["current_phase"] = "6_integration"
        state["checkpoint"] = {"next": "Engineer walkthrough"}
        (self.directory / "state.json").write_text(json.dumps(state))
        return state

    def test_integration_checklist_preserves_unrelated_state_and_history(self):
        state = self.phase6()
        items = [{"id": "I1", "title": "Compile", "status": "done", "notes": "Editor clean"},
                 {"id": "I2", "title": "Registry", "status": "not_applicable", "notes": "No registry"}]
        state = update_state(self.directory, "integration-checklist", {"items": items}, state["revision"])
        self.assertEqual(state["integration_checklist"], items)
        self.assertEqual(state["checkpoint"], {"next": "Engineer walkthrough"})
        projection = (self.directory / "Feature_Progress.md").read_text()
        self.assertIn('"notes": "Editor clean"', projection)
        self.assertLess(projection.index('"id": "I1"'), projection.index('"id": "I2"'))
        self.assertLess(projection.index("## Checkpoint"), projection.index("## Integration checklist"))
        self.assertLess(projection.index("## Integration checklist"), projection.index("## Gates Passed"))
        with self.assertRaises(StateError):
            update_state(self.directory, "gate", {"phase_completed": "Phase 6", "next_phase": "7_verification"}, state["revision"])
        state = update_state(self.directory, "phase-report", {"phase": "6_integration", "path": "Integration.md"}, state["revision"])
        state = update_state(self.directory, "gate", {"phase_completed": "Phase 6", "gate_confirmed_by": "Engineer", "next_phase": "7_verification"}, state["revision"])
        self.assertEqual(state["integration_checklist"], items)
        self.assertEqual(load_state(self.directory)["integration_checklist"], items)
        # The checklist stays writable through the feature's final verification phase too --
        # that phase's own audit work can resolve items left open during integration/implementation.
        state = update_state(self.directory, "integration-checklist", {"items": []}, state["revision"])
        self.assertEqual(state["integration_checklist"], [])
        state = update_state(self.directory, "phase-report", {"phase": "7_verification", "path": "Verification.md"}, state["revision"])
        state = update_state(self.directory, "gate", {"phase_completed": "Phase 7", "gate_confirmed_by": "Engineer", "next_phase": "8_retrospective"}, state["revision"])
        with self.assertRaises(StateError):
            update_state(self.directory, "integration-checklist", {"items": []}, state["revision"])

    def test_invalid_integration_checklist_never_writes(self):
        self.phase6()
        valid = {"id": "I1", "title": "Compile", "status": "todo", "notes": ""}
        invalid = [None, {}, [None], [dict(valid, id=" ")], [dict(valid, title="")],
                   [dict(valid, status="unknown")], [dict(valid, notes=1)],
                   [dict(valid, status="not_applicable", notes=" ")], [valid, valid],
                   [dict(valid, status="in_progress"), dict(valid, id="I2", status="in_progress")]]
        before = {p.name: p.read_bytes() for p in (self.directory / "state.json", self.directory / "Feature_Progress.md")}
        for items in invalid:
            with self.subTest(items=items), self.assertRaises(StateError):
                update_state(self.directory, "integration-checklist", {"items": items}, 1)
        for payload in ({}, {"items": [], "checkpoint": {}}):
            with self.assertRaises(StateError):
                update_state(self.directory, "integration-checklist", payload, 1)
        self.assertEqual(before, {self.directory.joinpath(n).name: self.directory.joinpath(n).read_bytes() for n in before})

    def test_integration_checklist_stale_wrong_phase_and_closed_refused(self):
        state = self.phase6()
        state = update_state(self.directory, "integration-checklist", {"items": [{"id": "I1", "title": "Compile", "status": "in_progress", "notes": "Running"}]}, 1)
        before = (self.directory / "state.json").read_bytes(), (self.directory / "Feature_Progress.md").read_bytes()
        with self.assertRaises(StateError):
            update_state(self.directory, "integration-checklist", {"items": []}, 1)
        self.assertEqual(before, ((self.directory / "state.json").read_bytes(), (self.directory / "Feature_Progress.md").read_bytes()))
        for phase, status in (("5_unit_tests", "in_progress"), ("6_integration", "on_hold"), ("6_integration", "complete")):
            state.update(current_phase=phase, status=status)
            (self.directory / "state.json").write_text(json.dumps(state))
            with self.assertRaises(StateError):
                update_state(self.directory, "integration-checklist", {"items": []}, state["revision"])

    def test_historical_integration_checklist_defaults_without_invented_outcomes(self):
        state = create_state(self.directory)
        del state["integration_checklist"]
        (self.directory / "state.json").write_text(json.dumps(state))
        self.assertEqual(load_state(self.directory)["integration_checklist"], [])
        state = update_state(self.directory, "render", {}, state["revision"])
        self.assertIn("Checklist not recorded", (self.directory / "Feature_Progress.md").read_text())
        self.assertEqual(state["revision"], 1)

    def test_artifact_escape_rejected_without_write(self):
        create_state(self.directory)
        with self.assertRaises(StateError):
            update_state(self.directory, "artifact", {"role": "gdd", "path": "../secret.md"}, 1)
        self.assertEqual(load_state(self.directory)["revision"], 1)

    def test_milestone_report_merges_by_label_and_registers_artifact(self):
        create_state(self.directory)
        state = update_state(self.directory, "milestone-report", {"label": "V0 Summary", "path": "Feature_V0Summary.md"}, 1)
        self.assertEqual(state["milestone_reports"], [{"label": "V0 Summary", "path": "Feature_V0Summary.md"}])
        self.assertIn("Feature_V0Summary.md", state["artifacts"])
        state = update_state(self.directory, "milestone-report", {"label": "V0 Summary", "path": "Feature_V0Summary2.md"}, state["revision"])
        self.assertEqual(state["milestone_reports"], [{"label": "V0 Summary", "path": "Feature_V0Summary2.md"}])
        with self.assertRaises(StateError):
            update_state(self.directory, "milestone-report", {"label": "", "path": "x.md"}, state["revision"])
        with self.assertRaises(StateError):
            update_state(self.directory, "milestone-report", {"label": "Escape", "path": "../secret.md"}, state["revision"])

    def test_missing_milestone_reports_key_loads_as_empty_list(self):
        create_state(self.directory)
        raw = json.loads((self.directory / "state.json").read_text())
        del raw["milestone_reports"]
        (self.directory / "state.json").write_text(json.dumps(raw))
        self.assertEqual(load_state(self.directory)["milestone_reports"], [])

    def test_sources_of_truth_role_must_be_a_nonempty_string(self):
        create_state(self.directory)
        for bad_role in (3, "", "   "):
            raw = json.loads((self.directory / "state.json").read_text())
            raw["sources_of_truth"] = [{"kind": "confluence", "id": "1", "title": "TDD",
                                        "version": 1, "role": bad_role}]
            (self.directory / "state.json").write_text(json.dumps(raw))
            with self.assertRaises(StateError):
                load_state(self.directory)

    def test_sources_of_truth_role_accepted_via_checkpoint(self):
        create_state(self.directory)
        state = update_state(self.directory, "checkpoint", {"sources_of_truth": [
            {"kind": "confluence", "id": "1", "title": "TDD", "version": 1, "role": "tdd"},
            {"kind": "miro", "id": "uX==", "title": "TDD", "role": "concrete_class_diagram"},
        ]}, load_state(self.directory)["revision"])
        self.assertEqual(state["sources_of_truth"][0]["role"], "tdd")

    def test_sources_of_truth_tolerates_real_world_heterogeneous_entries(self):
        # Reproduces shapes actually seen in production Features/*/state.json: a bare-string
        # legacy entry (migration tolerance), a `kind: file` local-reference entry with no
        # id/title/version, and a `miro` entry with no version. None carry the new `role` field,
        # and all must still load without raising -- the role check must not tighten the
        # existing, intentionally freeform shape of entries that omit it.
        create_state(self.directory)
        raw = json.loads((self.directory / "state.json").read_text())
        raw["sources_of_truth"] = [
            "https://example.com",
            {"kind": "file", "path": "~/Desktop/Notes.md", "note": "decision thread"},
            {"kind": "miro", "id": "uXjVEUPQR-Q=", "title": "[TDD] Example",
             "frames": ["Components (123)", "Request Flow (124)"]},
        ]
        (self.directory / "state.json").write_text(json.dumps(raw))
        self.assertEqual(load_state(self.directory)["sources_of_truth"], raw["sources_of_truth"])

    def legacy(self, extra=""):
        source = self.directory / "Feature_Progress.md"
        text = '''# Feature
```yaml
feature: "Feature"
current_phase: "1_intake"
status: "in_progress"
sessions: [session_12345678]
sources_of_truth:
  - https://example.com
  - {kind: confluence, id: "123", version: 2}
```
## Checkpoint
```yaml
  in_flight:
    - "Draft"
  next: "Review"
```
## Gates Passed
```yaml
phase_handoff:
  phase_completed: "Phase 1 — Intake"
  gate_confirmed_by: "Engineer"
```
## Custom notes
Keep me exactly.
''' + extra
        source.write_text(text)
        return source, text

    def test_migration_dry_run_preserves_unknown_sections_and_is_repeatable(self):
        source, text = self.legacy()
        self.assertEqual(migrate_feature(self.directory)["status"], "ready")
        self.assertFalse((self.directory / "state.json").exists())
        self.assertEqual(source.read_text(), text)
        self.assertEqual(migrate_feature(self.directory, True)["status"], "migrated")
        state = load_state(self.directory)
        self.assertEqual(state["checkpoint"]["in_flight"], ["Draft"])
        self.assertIn("Keep me exactly.", state["legacy_notes"][0])
        self.assertEqual((self.directory / "legacy-backup" / source.name).read_text(), text)
        update_state(self.directory, "checkpoint", {"checkpoint": {"next": "New work"}}, 1)
        self.assertEqual(migrate_feature(self.directory, True)["status"], "already_migrated")
        self.assertEqual(load_state(self.directory)["checkpoint"]["next"], "New work")

    def test_import_artifacts_detects_current_and_legacy_diagram_roles(self):
        (self.directory / "Diagrams").mkdir()
        for name in ("01_ClassDiagram.mmd", "01b_ConcreteClassDiagram.mmd",
                     "02_FlowDiagram.mmd", "03_SequenceDiagram.mmd", "03_LifeCycleDiagram.mmd"):
            (self.directory / "Diagrams" / name).write_text("%% stub")
        state = {"feature": "Feature", "artifact_roles": {}}
        _import_artifacts(self.directory, state)
        self.assertEqual(state["artifact_roles"], {
            "framework_class_diagram": "Diagrams/01_ClassDiagram.mmd",
            "concrete_class_diagram": "Diagrams/01b_ConcreteClassDiagram.mmd",
            "flow_diagram": "Diagrams/02_FlowDiagram.mmd",
            "sequence_diagram": "Diagrams/03_SequenceDiagram.mmd",
            "life_cycle_diagram": "Diagrams/03_LifeCycleDiagram.mmd",
        })

    def test_review_migration_disambiguates_ids_rebases_files_and_preserves_status(self):
        self.legacy()
        for name in ("Feature_TDD.md", "Feature_GDD.md"):
            (self.directory / (name + ".review.json")).write_text(json.dumps({"threads": [{
                "id": "t1", "status": "addressed", "anchor": {"kind": "text", "file": name, "quote": "word"},
                "replies": [{"text": "Feedback", "author": "engineer"}]}]}))
        migrate_feature(self.directory, True)
        reviews = json.loads((self.directory / "review.json").read_text())
        self.assertEqual([thread["id"] for thread in reviews["threads"]], ["t1", "t2"])
        self.assertEqual({thread["anchor"]["file"] for thread in reviews["threads"]}, {"Feature_TDD.md", "Feature_GDD.md"})
        self.assertTrue(all(thread["status"] == "addressed" for thread in reviews["threads"]))
        self.assertTrue(all(thread["migration_origin"]["id"] == "t1" for thread in reviews["threads"]))

    def test_unsupported_legacy_syntax_blocks_all_writes(self):
        self.legacy()
        source = self.directory / "Feature_Progress.md"
        source.write_text(source.read_text().replace('next: "Review"', 'next: |\n    ambiguous'))
        self.assertEqual(migrate_feature(self.directory, True)["status"], "blocked")
        self.assertFalse((self.directory / "state.json").exists())
        self.assertFalse((self.directory / "legacy-backup").exists())

    def test_tdd_status_conflict_blocks_migration(self):
        self.legacy()
        (self.directory / "Feature_TaskList.md").write_text('- {id: T1, status: "[ ]", title: "Build"}\n')
        (self.directory / "Feature_TDD.md").write_text('| T1 | Build | Description | Andrea | [x] |\n')
        report = migrate_feature(self.directory, True)
        self.assertEqual(report["status"], "blocked")
        self.assertIn("conflicts", report["errors"][0])
        self.assertFalse((self.directory / "state.json").exists())

    def test_numeric_task_list_ids_import_as_t_ids(self):
        self.legacy()
        (self.directory / "Feature_TaskList.md").write_text(
            '    - {id: 1,  status: "[x]", task: "Build"}\n    - {id: 12, status: "[ ]", task: "Wrap in #if !RC"}\n')
        self.assertEqual(migrate_feature(self.directory, True)["status"], "migrated")
        tasks = load_state(self.directory)["tasks"]
        self.assertEqual([(task["id"], task["status"]) for task in tasks], [("T1", "done"), ("T12", "todo")])
        self.assertEqual(tasks[1]["task"], "Wrap in #if !RC")

    def test_apply_rejects_sources_changed_since_dryrun(self):
        source, text = self.legacy()
        report = migrate_feature(self.directory)
        source.write_text(text + "\nNew context\n")
        applied = migrate_feature(self.directory, True, report["fingerprint"])
        self.assertEqual(applied["status"], "blocked")
        self.assertFalse((self.directory / "state.json").exists())

    def test_migration_refuses_differing_existing_backup(self):
        source, _ = self.legacy()
        backup = self.directory / "legacy-backup"
        backup.mkdir()
        (backup / source.name).write_text("Earlier original")
        self.assertEqual(migrate_feature(self.directory, True)["status"], "blocked")
        self.assertEqual((backup / source.name).read_text(), "Earlier original")
        self.assertFalse((self.directory / "state.json").exists())


if __name__ == "__main__":
    unittest.main()
