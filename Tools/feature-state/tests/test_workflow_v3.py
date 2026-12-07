from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from feature_state import (OPTIONAL_DESIGN_SECTIONS, REQUIRED_DESIGN_SECTIONS, WORKFLOWS,
                           StateError, create_state, update_state)


class WorkflowV3Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name) / "Feature"
        self.state = create_state(self.directory)
        self.phases = WORKFLOWS[3]

    def update(self, operation, **payload):
        self.state = update_state(self.directory, operation, payload, self.state["revision"])

    def report(self, number):
        path = f"Report{number}.md"
        (self.directory / path).write_text(f"# Approved evidence for Phase {number}")
        self.update("phase-report", phase=self.phases[number - 1], path=path)

    def gate(self, number, **extra):
        payload = dict(phase_completed=f"Phase {number}", gate_confirmed_by="Engineer", **extra)
        if number < len(self.phases):
            payload["next_phase"] = self.phases[number]
        self.update("gate", **payload)

    def test_gate_one_requires_confirmed_gdd_and_discovery_evidence(self):
        self.assertEqual(self.state["workflow_version"], 3)
        self.assertEqual(self.state["current_phase"], self.phases[0])
        with self.assertRaisesRegex(StateError, "phase report required"):
            self.gate(1, gdd_confirmed=True, gdd_source="Project GDD v1")
        self.update("phase-report", phase=self.phases[0], path="Missing.md")
        with self.assertRaisesRegex(StateError, "feature-local file"):
            self.gate(1, gdd_confirmed=True, gdd_source="Project GDD v1")
        self.report(1)
        before = (self.directory / "state.json").read_bytes()
        for evidence in ({}, {"gdd_confirmed": True}, {"gdd_confirmed": "true", "gdd_source": "GDD"}):
            with self.assertRaisesRegex(StateError, "confirmed GDD"):
                self.gate(1, **evidence)
            self.assertEqual(before, (self.directory / "state.json").read_bytes())
        self.gate(1, gdd_confirmed=True, gdd_source="Project GDD v1")
        self.assertEqual(self.state["current_phase"], self.phases[1])
        self.assertEqual(self.state["tdd_sections"], {})
        self.assertEqual(self.state["gates"][0]["gdd_source"], "Project GDD v1")

    def test_gate_two_requires_each_artifact_and_decision(self):
        self.report(1)
        self.gate(1, gdd_confirmed=True, gdd_source="GDD")
        self.report(2)
        for role in ("tdd", "task_list", "use_cases"):
            with self.assertRaisesRegex(StateError, f"{role} must be registered"):
                self.gate(2)
            path = role + ".md"
            (self.directory / path).write_text(f"# {role}")
            self.update("artifact", role=role, path=path)
        sections = dict.fromkeys(REQUIRED_DESIGN_SECTIONS, "approved")
        sections.update(dict.fromkeys(OPTIONAL_DESIGN_SECTIONS, "approved"))
        sections["CS Strategy"] = "drafting"
        self.update("checkpoint", tdd_sections=sections)
        with self.assertRaisesRegex(StateError, "CS Strategy"):
            self.gate(2)
        sections["CS Strategy"] = "not_applicable"
        with self.assertRaisesRegex(StateError, "require a reason"):
            self.update("checkpoint", tdd_sections=sections)
        self.update("checkpoint", tdd_sections=sections,
                    optional_section_reasons={"CS Strategy": "No CS intervention"})
        self.gate(2)
        self.assertEqual(self.state["current_phase"], self.phases[2])
        self.assertEqual(self.state["tdd_sections"], sections)
        for number in (3, 4):
            self.report(number)
            self.gate(number)
        self.assertEqual(self.state["status"], "complete")
