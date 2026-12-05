"""resume_launch.py against small synthetic fixture trees (never the real repo or home dir).

    python3 -m unittest discover -s Tools/session-lifecycle/tests -p 'test_*.py'
"""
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
        self.assertEqual((agent, model), ("codex", "luna"))

    def test_no_marker_falls_back_to_session_agent(self):
        agent, model = resume_launch.detect_agent(self.repo_root, {"project_dir": str(self.repo_root), "agent": "codex"})
        self.assertEqual((agent, model), ("codex", "luna"))

    def test_no_marker_no_session_agent_defaults_claude(self):
        agent, model = resume_launch.detect_agent(self.repo_root, {"project_dir": str(self.repo_root)})
        self.assertEqual((agent, model), ("claude", "haiku"))


class BuildCommandTests(unittest.TestCase):
    def test_claude_command(self):
        self.assertEqual(resume_launch.build_command("claude", "haiku", "do it"),
                          ["claude", "--model", "haiku", "do it"])

    def test_codex_command(self):
        self.assertEqual(resume_launch.build_command("codex", "luna", "do it"),
                          ["codex", "exec", "--model", "luna", "do it"])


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
        self.assertEqual(result["command"], ["codex", "exec", "--model", "luna-pro", "/resume-work FooBar"])

    def test_rejects_unknown_feature(self):
        self.patch_features([{"feature": "Other", "model": "sonnet"}])
        with self.assertRaises(ValueError):
            resume_launch.resume_feature(self.repo_root, "FooBar", dry_run=True)


if __name__ == "__main__":
    unittest.main()
