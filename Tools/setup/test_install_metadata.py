"""Integration checks for first-install host metadata placement."""

import argparse
import contextlib
import io
import json
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


INSTALLER = Path(__file__).with_name("install.py")
CORE_ROOT = INSTALLER.parents[2]
INSTALL_SH = Path(__file__).with_name("install.sh")


class MetadataInstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.externals = self.root / "GitIgnoreExternals"
        self.externals.mkdir()
        (self.externals / "AIAgentCoreRules").symlink_to(CORE_ROOT, target_is_directory=True)
        # install.py registers every installed project with dashboard_projects -- isolate every
        # test here from the real ~/.dashboard_config, the way DASHBOARD_RUNTIME_DIR isolates the
        # dashboard's own runtime state in its own tests. Without this, running this suite would
        # write the test's throwaway project roots into the developer's actual registry.
        self.dashboard_config = tempfile.TemporaryDirectory()
        self.addCleanup(self.dashboard_config.cleanup)

    def run_install(self, *args):
        environment = dict(os.environ, DASHBOARD_CONFIG_DIR=self.dashboard_config.name)
        return subprocess.run(
            [sys.executable, "-B", str(INSTALLER), "--project", str(self.root), *args],
            capture_output=True, text=True, env=environment,
        )

    def dashboard_roots(self):
        path = Path(self.dashboard_config.name) / "projects.json"
        return json.loads(path.read_text())["roots"] if path.is_file() else []

    def test_project_location_creates_committable_metadata_and_wires_agents(self):
        result = self.run_install("install", "--agent", "both", "--metadata-location", "project")
        self.assertEqual(result.returncode, 0, result.stderr)
        host = self.root / "AIMetaData"
        self.assertTrue((host / "Rules/ProjectRules.md").is_file())
        self.assertTrue((host / "SystemIndex.md").is_file())
        self.assertIn("@AIMetaData/SystemIndex.md", (self.root / "CLAUDE.md").read_text())
        self.assertIn("AIMetaData/SystemIndex.md", (self.root / "AGENTS.md").read_text())
        self.assertIn("AIMetaData/", subprocess.run(
            ["git", "status", "--short", "--untracked-files=normal"], cwd=self.root,
            capture_output=True, text=True, check=True,
        ).stdout)
        settings = json.loads((self.root / ".claude/settings.json").read_text())
        self.assertIn("GitIgnoreExternals", settings["worktree"]["symlinkDirectories"])
        self.assertEqual(self.run_install("install", "--agent", "both").returncode, 0)

    def test_install_registers_project_for_the_dashboard(self):
        result = self.run_install("install", "--metadata-location", "project")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("dashboard: register ", result.stdout)
        self.assertEqual(self.dashboard_roots(), [str(self.root.resolve())])

    def test_reinstall_does_not_duplicate_the_dashboard_registration(self):
        self.run_install("install", "--metadata-location", "project")
        result = self.run_install("install", "--metadata-location", "project")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("dashboard: register", result.stdout)
        self.assertEqual(self.dashboard_roots(), [str(self.root.resolve())])

    def test_check_preview_does_not_register(self):
        result = self.run_install("check", "--metadata-location", "project")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("dashboard: register ", result.stdout)
        self.assertEqual(self.dashboard_roots(), [])

    def test_default_reinstall_populates_and_refreshes_codex_skills(self):
        result = self.run_install("install", "--agent", "claude", "--metadata-location", "project")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.root / ".agents").exists())
        instructions = self.root / "AGENTS.md"
        instructions.write_text("# Existing project instructions\n")
        source = self.root / "AIMetaData/Skills/host-review"
        source.mkdir(parents=True)
        (source / "SKILL.md").write_text("---\nname: host-review\n---\n")
        codex_skills = self.root / ".agents/skills"
        codex_skills.mkdir(parents=True)
        retired = codex_skills / "retired-host"
        retired.symlink_to("../../AIMetaData/Skills/retired-host")
        local = codex_skills / "local-review"
        local.mkdir()
        (local / "SKILL.md").write_text("# Local skill\n")

        preview = self.run_install("check")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("skills: prune stale retired-host", preview.stdout)
        self.assertIn("skills: link host-review", preview.stdout)
        self.assertTrue(retired.is_symlink())
        self.assertFalse((codex_skills / "host-review").exists())

        result = self.run_install("install")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(retired.is_symlink())
        self.assertEqual((codex_skills / "audit").resolve(), CORE_ROOT.resolve() / "Skills/audit")
        self.assertEqual((codex_skills / "host-review").resolve(), source.resolve())
        self.assertEqual((self.root / ".claude/skills/host-review").resolve(), source.resolve())
        self.assertEqual((local / "SKILL.md").read_text(), "# Local skill\n")
        self.assertEqual(instructions.read_text(), "# Existing project instructions\n")

    def test_externals_location_and_check_preview(self):
        preview = self.run_install("check", "--metadata-location", "externals")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("GitIgnoreExternals/AIMetaData/SystemIndex.md", preview.stdout)
        self.assertFalse((self.externals / "AIMetaData").exists())
        result = self.run_install("install", "--metadata-location", "externals")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.externals / "AIMetaData/SystemIndex.md").exists())
        self.assertIn("@GitIgnoreExternals/AIMetaData/SystemIndex.md", (self.root / "CLAUDE.md").read_text())

    def test_unconfigured_noninteractive_install_requires_location(self):
        result = self.run_install("install")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--metadata-location", result.stderr)
        self.assertFalse((self.root / "AIMetaData").exists())

    def test_project_location_rejects_ignored_metadata(self):
        (self.root / ".gitignore").write_text("AIMetaData/\n")
        result = self.run_install("install", "--metadata-location", "project")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ignored by git", result.stderr)
        self.assertFalse((self.root / "AIMetaData").exists())

    def test_existing_external_layer_does_not_prompt_or_move(self):
        legacy = self.externals / "ExistingHost"
        legacy.mkdir()
        (legacy / "SystemIndex.md").write_text("# Existing index\n")
        result = self.run_install("install")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.root / "AIMetaData").exists())
        self.assertFalse((self.externals / "AIMetaData").exists())

    def test_documentation_layer_is_discovered_without_root_alias(self):
        host = self.root / "Documentation/AIMetaData"
        host.mkdir(parents=True)
        (host / "SystemIndex.md").write_text("# Project index\n")
        preview = self.run_install("check", "--agent", "codex")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("layers: AIAgentCoreRules, AIMetaData", preview.stdout)
        self.assertNotIn("host metadata: choose a location", preview.stdout)
        result = self.run_install("install", "--agent", "both", "--metadata-location", "project")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Documentation/AIMetaData/SystemIndex.md", (self.root / "AGENTS.md").read_text())
        self.assertIn("@Documentation/AIMetaData/SystemIndex.md", (self.root / "CLAUDE.md").read_text())
        self.assertFalse((self.root / "AIMetaData").exists())
        (self.root / "AIMetaData").symlink_to(host, target_is_directory=True)
        self.assertEqual(self.run_install("check", "--agent", "codex").returncode, 0)

    def test_distinct_root_and_documentation_layers_conflict(self):
        (self.root / "Documentation/AIMetaData").mkdir(parents=True)
        (self.root / "AIMetaData").mkdir()
        result = self.run_install("check", "--agent", "codex")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("host metadata exists in both", result.stderr)

    def test_other_external_tool_does_not_hide_location_picker(self):
        (self.externals / "OtherTool").mkdir()
        result = self.run_install("install")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--metadata-location", result.stderr)

    def test_documentation_defaults_and_custom_targets_are_persisted(self):
        result = self.run_install("install", "--agent", "codex", "--metadata-location", "project",
                                  "--features-dir", "Assets/Documentation/Features",
                                  "--design-documents-dir", "Assets/Documentation/DesignDocuments")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.root / ".claude").exists())
        path = self.root / "ai-agent-core.json"
        value = json.loads(path.read_text())
        self.assertEqual(value["paths"]["features"], "Assets/Documentation/Features")
        value["custom"] = {"keep": True}
        path.write_text(json.dumps(value))
        before = path.read_bytes()
        result = self.run_install("install", "--agent", "codex")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(path.read_bytes(), before)
        result = self.run_install("install", "--agent", "codex", "--features-dir", "Different")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("already defines", result.stderr)
        self.assertEqual(path.read_bytes(), before)

    def test_config_preview_is_read_only_and_bad_paths_do_not_scaffold(self):
        result = self.run_install("check", "--agent", "codex", "--metadata-location", "project",
                                  "--features-dir", "Assets/Documentation/Features")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ai-agent-core.json", result.stdout)
        self.assertFalse((self.root / "ai-agent-core.json").exists())
        self.assertFalse((self.root / "Assets").exists())
        result = self.run_install("install", "--agent", "codex", "--metadata-location", "project",
                                  "--features-dir", "../Outside")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "AIMetaData").exists())
        self.assertFalse((self.root / "ai-agent-core.json").exists())

    def test_picker_selects_project_root(self):
        spec = importlib.util.spec_from_file_location("setup_install", INSTALLER)
        installer = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(INSTALLER.parent))
        try:
            spec.loader.exec_module(installer)
        finally:
            sys.path.pop(0)
        layers = installer.find_layers(str(self.root))
        args = type("Args", (), {"metadata_location": None, "dry_run": False})()
        with mock.patch.object(installer.sys.stdin, "isatty", return_value=True), \
             mock.patch("builtins.input", return_value="2"):
            self.assertEqual(installer.choose_host_location(args, str(self.root), layers), "project")

    def test_skill_moved_between_layers_is_relinked_in_one_run(self):
        spec = importlib.util.spec_from_file_location("setup_install", INSTALLER)
        installer = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(INSTALLER.parent))
        try:
            spec.loader.exec_module(installer)
        finally:
            sys.path.pop(0)
        core = self.root / "Core"
        host = self.root / "Host"
        (core / "Skills/uses").mkdir(parents=True)
        (core / "Skills/uses/SKILL.md").write_text("---\nname: uses\n---\n")
        (host / "Skills").mkdir(parents=True)
        skills_dir = self.root / ".claude/skills"
        skills_dir.mkdir(parents=True)
        (skills_dir / "uses").symlink_to("../../Host/Skills/uses")   # skill moved Host -> Core
        layers = [("Core", str(core)), ("Host", str(host))]

        preview = []
        installer.install_skills(str(self.root), layers, True, preview)
        self.assertTrue(any("prune stale uses" in line for line in preview), preview)
        self.assertTrue(any(line.startswith("skills: link uses") for line in preview), preview)
        self.assertFalse(any("CONFLICT" in line for line in preview), preview)

        log = []
        installer.install_skills(str(self.root), layers, False, log)
        self.assertEqual((skills_dir / "uses").resolve(), (core / "Skills/uses").resolve())


class BootstrapTests(unittest.TestCase):
    """A project without a linked core, installed from a core checkout outside it."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / "Game"
        (self.root / "Sub").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.env = {key: value for key, value in os.environ.items() if key != "CLAUDE_PROJECT_DIR"}
        self.env["GIT_CONFIG_GLOBAL"] = os.devnull   # the engineer's global *GitIgnore* pattern would hide the warning
        self.dashboard_config = tempfile.TemporaryDirectory()
        self.addCleanup(self.dashboard_config.cleanup)
        self.env["DASHBOARD_CONFIG_DIR"] = self.dashboard_config.name   # isolate from the real ~/.dashboard_config

    def run_script(self, *args, cwd=None, shell=None):
        command = [shell, str(INSTALL_SH)] if shell else [str(INSTALL_SH)]
        return subprocess.run(command + list(args), cwd=cwd or self.root / "Sub", env=self.env,
                              capture_output=True, text=True, stdin=subprocess.DEVNULL)

    def test_install_links_core_into_a_fresh_project(self):
        link = self.root / "GitIgnoredExternals/AIAgentCoreRules"
        preview = self.run_script("check", "--metadata-location", "externals")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("core: link GitIgnoredExternals/AIAgentCoreRules", preview.stdout)
        self.assertIn("not ignored by git", preview.stdout)
        self.assertFalse(link.exists())
        self.assertFalse((self.root / ".agents").exists())
        result = self.run_script("--metadata-location", "externals", "--defaults")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(link.resolve(), CORE_ROOT.resolve())
        self.assertTrue((self.root / ".claude/skills/audit").exists())
        self.assertEqual((self.root / ".agents/skills/audit").resolve(), CORE_ROOT.resolve() / "Skills/audit")
        self.assertTrue((self.root / "AGENTS.md").is_file())
        again = self.run_script("check")
        self.assertIn("up to date", again.stdout)

    def test_install_sets_statusline_with_this_projects_absolute_core_path(self):
        self.run_script("--metadata-location", "externals", "--defaults")
        settings = json.loads((self.root / ".claude/settings.json").read_text())
        expected = str(self.root / "GitIgnoredExternals/AIAgentCoreRules")   # the symlink path, not its target
        self.assertEqual({"type": "command",
                          "command": f"python3 {expected}/Tools/session-lifecycle/session_lifecycle.py statusline"},
                         settings["statusLine"])

    def test_install_never_overwrites_an_existing_statusline(self):
        claude_dir = self.root / ".claude"
        claude_dir.mkdir()
        (claude_dir / "settings.json").write_text(json.dumps({"statusLine": {"type": "command", "command": "mine.sh"}}))
        result = self.run_script("--metadata-location", "externals", "--defaults")
        self.assertEqual(result.returncode, 0, result.stderr)
        settings = json.loads((claude_dir / "settings.json").read_text())
        self.assertEqual({"type": "command", "command": "mine.sh"}, settings["statusLine"])
        self.assertNotIn("statusLine", result.stdout)   # silent skip, like an already-present hook

    def test_install_from_the_core_checkout_itself_self_hosts(self):
        """Backlog/0032: AIAgentCoreRules installing into itself (no host project above it) is a
        supported dogfood case, not a refusal -- `check` from the real checkout previews a
        self-hosted setup without writing anything (dry run)."""
        result = self.run_script("check", cwd=CORE_ROOT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("checkout itself", result.stderr)
        self.assertIn("core: self-hosting", result.stdout)

    def test_missing_project_folder_is_refused(self):
        result = self.run_script("--project", str(self.root / "Missing"), "check")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("does not exist", result.stderr)
        self.assertFalse((self.root / "Missing").exists())

    def test_script_runs_from_zsh_and_sh(self):
        for shell in ("zsh", "sh"):
            if not shutil.which(shell):
                continue
            result = self.run_script("check", "--metadata-location", "externals", shell=shell)
            self.assertEqual(result.returncode, 0, f"{shell}: {result.stderr}")
            self.assertIn("core: link", result.stdout)

    def test_sourcing_leaves_the_calling_shell_alive_and_unchanged(self):
        shells = {"bash": "bash --norc -i -c", "zsh": "zsh -f -i -c"}
        for shell, launcher in shells.items():
            if not shutil.which(shell):
                continue
            script = f"source '{INSTALL_SH}'; echo alive=$?; [[ -o errexit ]] && echo errexit-on"
            result = subprocess.run(launcher.split() + [script], cwd=self.root, env=self.env,
                                    capture_output=True, text=True, stdin=subprocess.DEVNULL)
            self.assertIn("alive=2", result.stdout, f"{shell}: {result.stderr}")
            self.assertNotIn("errexit-on", result.stdout, shell)
            self.assertIn("instead of sourcing", result.stderr, shell)


class SelfHostingTests(unittest.TestCase):
    """A standalone checkout installing into itself -- CORE_ROOT patched to a throwaway git repo
    so a real (non-dry-run) install can be exercised without touching the live AIAgentCoreRules
    checkout this suite runs from (see BootstrapTests for that read-only, dry-run coverage)."""

    def setUp(self):
        spec = importlib.util.spec_from_file_location("setup_install_selfhost", INSTALLER)
        self.installer = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(INSTALLER.parent))
        try:
            spec.loader.exec_module(self.installer)
        finally:
            sys.path.pop(0)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.installer.CORE_ROOT = str(self.root)
        self.installer.dashboard_projects = None   # isolate from the real ~/.dashboard_config
        (self.root / "Skills" / "demo").mkdir(parents=True)
        (self.root / "Skills" / "demo" / "SKILL.md").write_text("---\nname: demo\n---\n")

    def install(self, dry_run=False):
        args = argparse.Namespace(dry_run=dry_run, agent="both", semantic_search="no")
        with contextlib.redirect_stdout(io.StringIO()) as output:
            returncode = self.installer.cmd_install(args, str(self.root))
        return returncode, output.getvalue()

    def test_self_host_install_links_core_to_itself(self):
        returncode, log = self.install()
        self.assertEqual(returncode, 0, log)
        self.assertIn("core: self-hosting", log)

    def test_self_host_claude_md_imports_are_root_relative(self):
        self.install()
        content = (self.root / "CLAUDE.md").read_text()
        self.assertIn("@Rules/MetaRouter.md", content)
        self.assertIn("@Rules/StopAndVerify.md", content)
        self.assertIn("@Rules/CoreTags.md", content)
        self.assertIn("@Rules/GovernancePolicy.md", content)
        self.assertNotIn("GitIgnoredExternals", content)
        self.assertNotIn("GitIgnoreExternals", content)

    def test_self_host_settings_hooks_drop_the_externals_prefix(self):
        self.install()
        settings = json.loads((self.root / ".claude/settings.json").read_text())
        start_hook = settings["hooks"]["SessionStart"][0]["hooks"][0]["command"]
        self.assertIn("python3 Tools/session-lifecycle/session_lifecycle.py hook-start", start_hook)
        self.assertNotIn("GitIgnoredExternals", start_hook)
        self.assertEqual(
            {"type": "command", "command": f"python3 {self.root}/Tools/session-lifecycle/session_lifecycle.py statusline"},
            settings["statusLine"],
        )
        self.assertNotIn("GitIgnoredExternals", settings["worktree"]["symlinkDirectories"])
        self.assertIn(".claude/skills", settings["worktree"]["symlinkDirectories"])

    def test_self_host_skips_host_metadata_and_project_config(self):
        returncode, log = self.install()
        self.assertEqual(returncode, 0, log)
        self.assertIn("host metadata: skipped", log)
        self.assertIn("ai-agent-core.json: skipped", log)
        self.assertFalse((self.root / "ai-agent-core.json").exists())
        self.assertFalse((self.root / "AIMetaData").exists())

    def test_self_host_links_its_own_skills(self):
        self.install()
        for directory in (".claude/skills", ".agents/skills"):
            link = self.root / directory / "demo"
            self.assertTrue(link.is_symlink())
            self.assertEqual(link.resolve(), (self.root / "Skills/demo").resolve())

    def test_self_host_check_previews_without_writing(self):
        returncode, log = self.install(dry_run=True)
        self.assertEqual(returncode, 0, log)
        self.assertIn("core: self-hosting", log)
        self.assertFalse((self.root / "CLAUDE.md").exists())
        self.assertFalse((self.root / ".claude/settings.json").exists())


class DefaultCommandTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("setup_install", INSTALLER)
        self.installer = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(INSTALLER.parent))
        try:
            spec.loader.exec_module(self.installer)
        finally:
            sys.path.pop(0)

    def test_install_is_inserted_after_global_options(self):
        commands = ("install", "check", "prepare-worktree", "worktrees")
        default = self.installer.with_default_command
        self.assertEqual(default([], commands), ["install"])
        self.assertEqual(default(["--agent", "codex"], commands), ["install", "--agent", "codex"])
        self.assertEqual(default(["--project", "P", "--defaults"], commands), ["--project", "P", "install", "--defaults"])
        self.assertEqual(default(["--project=P"], commands), ["--project=P", "install"])
        self.assertEqual(default(["--project", "P", "check"], commands), ["--project", "P", "check"])
        self.assertEqual(default(["--help"], commands), ["--help"])


if __name__ == "__main__":
    unittest.main()
