"""resume_launch.py against small synthetic fixture trees (never the real repo or home dir).

    python3 -m unittest discover -s Tools/session-lifecycle/tests -p 'test_*.py'
"""
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import resume_launch  # noqa: E402
import new_session  # noqa: E402


class FixtureTestCase(unittest.TestCase):
    def setUp(self):
        self.repo_root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo_root, ignore_errors=True)
        self.launch_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.launch_dir, ignore_errors=True)
        patcher = mock.patch.object(new_session, "LAUNCH_DIR", str(self.launch_dir))
        patcher.start()
        self.addCleanup(patcher.stop)


class DetectAgentTests(FixtureTestCase):
    def test_claude_md_wins(self):
        (self.repo_root / 'CLAUDE.md').write_text("x")
        agent, model = resume_launch.detect_agent(self.repo_root, {"project_dir": str(self.repo_root)})
        self.assertEqual((agent, model), ("claude", "haiku"))

    def test_agents_md_means_codex(self):
        (self.repo_root / 'AGENTS.md').write_text("x")
        agent, model = resume_launch.detect_agent(self.repo_root, {"project_dir": str(self.repo_root)})
        self.assertEqual((agent, model), ("codex", None))

    def test_no_marker_falls_back_to_session_agent(self):
        agent, model = resume_launch.detect_agent(self.repo_root, {"project_dir": str(self.repo_root), "agent": "codex"})
        self.assertEqual((agent, model), ("codex", None))

    def test_no_marker_no_session_agent_defaults_claude(self):
        agent, model = resume_launch.detect_agent(self.repo_root, {"project_dir": str(self.repo_root)})
        self.assertEqual((agent, model), ("claude", "haiku"))


class BuildCommandTests(unittest.TestCase):
    def test_claude_command(self):
        self.assertEqual(resume_launch.build_command("claude", "haiku", "do it"),
                          ["claude", "--model", "haiku", "do it"])

    def test_codex_command(self):
        self.assertEqual(resume_launch.build_command("codex", None, "do it"),
                          ["codex", "do it"])


class SpawnTerminalTests(FixtureTestCase):
    def test_linux_uses_shared_launcher_with_server_arguments(self):
        with mock.patch.object(sys, "platform", "linux"), \
             mock.patch.object(new_session, "open_terminal") as open_terminal:
            result = resume_launch.spawn_terminal(str(self.repo_root), ["codex", "Implement item 0048"])
        launcher = Path(open_terminal.call_args.args[0])
        self.assertTrue(result.startswith("bash "))
        self.assertIn("exec codex 'Implement item 0048'", launcher.read_text())

    def test_linux_launch_error_propagates_to_server(self):
        with mock.patch.object(sys, "platform", "linux"), \
             mock.patch.object(new_session, "open_terminal",
                               side_effect=RuntimeError("No x-terminal-emulator found")):
            with self.assertRaisesRegex(RuntimeError, "No x-terminal-emulator"):
                resume_launch.spawn_terminal(str(self.repo_root), ["claude", "hello"])


class ActiveFeaturesTests(FixtureTestCase):
    def test_resolves_a_foreign_host_project_with_no_tools_directory_of_its_own(self):
        # self.repo_root has no Tools/ subtree at all -- the shape of a host project that only
        # reaches AIAgentCoreRules through a GitIgnore(d)Externals symlink. Before the fix,
        # active_features() assumed session_lifecycle.py lived under repo_root/Tools/... and
        # silently returned [] here, making every feature name look "unknown".
        features_root = self.repo_root / 'Assets' / 'GitIgnoreAssets' / 'Features'
        feature_dir = features_root / 'FooBar'
        feature_dir.mkdir(parents=True)
        (feature_dir / 'FooBar_Progress.md').write_text(
            'feature: "FooBar"\nstatus: "in_progress"\ncurrent_phase: "4_implementation"\n'
            'updated_at: "2026-01-01T00:00:00"\n')
        features = resume_launch.active_features(self.repo_root)
        self.assertEqual([f['feature'] for f in features], ['FooBar'])


class ResumeFeatureTests(FixtureTestCase):
    def patch_features(self, features):
        patcher = mock.patch.object(resume_launch, "active_features", return_value=features)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_resumes_known_feature_with_its_recommended_model(self):
        self.patch_features([{"feature": "FooBar", "model": "sonnet"}])
        result = resume_launch.resume_feature(self.repo_root, "FooBar", dry_run=True)
        self.assertEqual(result["agent"], "claude")
        self.assertEqual(result["command"], ["claude", "--model", "sonnet", "/resume-work FooBar"])
        self.assertTrue(result["run"].startswith("bash "))

    def test_falls_back_to_generic_model_when_feature_has_none(self):
        self.patch_features([{"feature": "FooBar", "model": None}])
        result = resume_launch.resume_feature(self.repo_root, "FooBar", dry_run=True)
        self.assertEqual(result["command"], ["claude", "--model", "haiku", "/resume-work FooBar"])

    def test_detects_codex_from_agents_md(self):
        (self.repo_root / "AGENTS.md").write_text("x")
        self.patch_features([{"feature": "FooBar", "model": "luna-pro"}])
        result = resume_launch.resume_feature(self.repo_root, "FooBar", dry_run=True)
        self.assertEqual(result["agent"], "codex")
        self.assertEqual(result["command"], ["codex", "--model", "luna-pro", "/resume-work FooBar"])

    def test_rejects_unknown_feature(self):
        self.patch_features([{"feature": "Other", "model": "sonnet"}])
        with self.assertRaises(ValueError):
            resume_launch.resume_feature(self.repo_root, "FooBar", dry_run=True)


class RepublishFeatureTests(FixtureTestCase):
    def patch_features(self, features):
        patcher = mock.patch.object(resume_launch, "active_features", return_value=features)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_pins_haiku_for_claude_regardless_of_feature_model_or_saved_config(self):
        self.patch_features([{"feature": "FooBar", "model": "sonnet"}])
        with mock.patch.object(resume_launch.launch_config, "read",
                                return_value={"agent_source": "claude", "default_model": "opus"}):
            result = resume_launch.republish_feature(self.repo_root, "FooBar", dry_run=True)
        self.assertEqual(result["agent"], "claude")
        self.assertEqual(result["model"], "haiku")
        self.assertEqual(result["command"][:3], ["claude", "--model", "haiku"])
        self.assertIn("FooBar", result["command"][-1])
        self.assertTrue(result["run"].startswith("bash "))

    def test_pins_no_model_flag_for_codex_regardless_of_saved_config(self):
        (self.repo_root / "AGENTS.md").write_text("x")
        self.patch_features([{"feature": "FooBar"}])
        with mock.patch.object(resume_launch.launch_config, "read",
                                return_value={"agent_source": "codex", "default_model": "luna-pro"}):
            result = resume_launch.republish_feature(self.repo_root, "FooBar", dry_run=True)
        self.assertEqual(result["agent"], "codex")
        self.assertIsNone(result["model"])
        self.assertEqual(result["command"][0], "codex")
        self.assertNotIn("--model", result["command"])

    def test_rejects_unknown_feature(self):
        self.patch_features([{"feature": "Other"}])
        with self.assertRaises(ValueError):
            resume_launch.republish_feature(self.repo_root, "FooBar", dry_run=True)

    def test_prompt_names_external_doc_pass_feature_and_sources_of_truth(self):
        self.patch_features([{"feature": "FooBar"}])
        result = resume_launch.republish_feature(self.repo_root, "FooBar", dry_run=True)
        prompt = result["command"][-1]
        self.assertIn("ExternalDocPass.md", prompt)
        self.assertIn("FooBar", prompt)
        self.assertIn("sources_of_truth", prompt)


class BatchLaunchTests(FixtureTestCase):
    def test_implement_uses_configured_provider_and_reconciles_prior_merge(self):
        for provider, skill in (("codex", "$resume-work"), ("claude", "/resume-work")):
            with self.subTest(provider=provider), \
                 mock.patch.object(resume_launch, "active_features", return_value=[{"feature": "Demo"}]), \
                 mock.patch.object(resume_launch, "resolve_launch", return_value=(provider, "model")), \
                 mock.patch.object(resume_launch, "spawn_terminal") as launch:
                resume_launch.resume_batch(self.repo_root, "Demo", "T2", 2, reconcile=True)
                project, command = launch.call_args.args
                self.assertEqual(project, str(self.repo_root))
                self.assertEqual(command[:3], [provider, "--model", "model"])
                self.assertTrue(command[-1].startswith(f"{skill} Demo — focus on task T2"))
                self.assertIn("First run publish-batch status", command[-1])

    def test_iteration_passes_notes_in_a_file_and_cleans_up_on_launch_failure(self):
        review = {"number": 7, "notes": [{"body": "Review evidence"}]}
        paths = []

        def fail_launch(project, command):
            self.assertNotIn("Review evidence", command[-1])
            path = Path(re.search(r"Read (.*?) for the", command[-1])[1])
            paths.append(path)
            self.assertEqual(json.loads(path.read_text()), review)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            raise RuntimeError("Terminal launch failed")

        with mock.patch.object(resume_launch, "active_features", return_value=[{"feature": "Demo"}]), \
             mock.patch.object(resume_launch, "resolve_launch", return_value=("codex", None)), \
             mock.patch.object(resume_launch, "spawn_terminal", side_effect=fail_launch):
            with self.assertRaisesRegex(RuntimeError, "Terminal launch failed"):
                resume_launch.resume_batch(self.repo_root, "Demo", "T2", 1, review=review)
        self.assertFalse(paths[0].exists())


if __name__ == "__main__":
    unittest.main()
