"""Installer's optional semantic-search step: never a real install, never a regression to the
existing idempotent "up to date" preview. The `ollama` CLI is a stub (OLLAMA_BIN env override),
never the real binary -- this suite must pass on a machine with no Ollama installed at all."""

import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

INSTALLER = Path(__file__).with_name("install.py")
CORE_ROOT = INSTALLER.parents[2]


def write_stub(path, body):
    path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


class SemanticSearchInstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        externals = self.root / "GitIgnoreExternals"
        externals.mkdir()
        (externals / "AIAgentCoreRules").symlink_to(CORE_ROOT, target_is_directory=True)
        self.dashboard_config = tempfile.TemporaryDirectory()
        self.addCleanup(self.dashboard_config.cleanup)
        self.bindir = tempfile.TemporaryDirectory()
        self.addCleanup(self.bindir.cleanup)
        self.base_env = dict(
            os.environ,
            DASHBOARD_CONFIG_DIR=self.dashboard_config.name,
            OLLAMA_EMBED_MODEL="wanted-model:latest",
        )

    def run_install(self, *args, env_overrides=None):
        environment = dict(self.base_env, **(env_overrides or {}))
        return subprocess.run(
            [sys.executable, "-B", str(INSTALLER), "--project", str(self.root), *args],
            capture_output=True, text=True, env=environment, stdin=subprocess.DEVNULL,
        )

    def stub_ollama_not_ready(self):
        stub = Path(self.bindir.name) / "ollama"
        write_stub(stub, "exit 1")  # service unreachable -- cli_found True, service_reachable False
        return str(stub)

    def stub_ollama_ready(self):
        stub = Path(self.bindir.name) / "ollama"
        write_stub(stub, "echo 'NAME'\necho 'wanted-model:latest'")
        return str(stub)

    def stub_ollama_ready_only_after_pull(self):
        """Simulates a real install: `list` reports the model missing until `pull` runs once."""
        marker = Path(self.bindir.name) / "pulled"
        stub = Path(self.bindir.name) / "ollama"
        write_stub(stub, f"""
case "$1" in
  list)
    echo 'NAME'
    if [ -f "{marker}" ]; then echo 'wanted-model:latest'; fi
    ;;
  pull)
    touch "{marker}"
    ;;
esac
""")
        return str(stub)

    def test_full_install_then_recheck_stays_up_to_date_when_ollama_unavailable(self):
        """The core regression guard: no --semantic-search flag, no tty, Ollama not installed at
        all (bare PATH, no OLLAMA_BIN stub) -- must stay exactly as silent as before this
        feature existed."""
        first = self.run_install("--metadata-location", "externals", "--defaults")
        self.assertEqual(first.returncode, 0, first.stderr)
        again = self.run_install("check")
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn("up to date", again.stdout)
        self.assertNotIn("semantic search", again.stdout)

    def test_semantic_search_no_flag_is_explicit_and_logged(self):
        result = self.run_install(
            "--metadata-location", "externals", "--defaults", "--semantic-search", "no",
            env_overrides={"OLLAMA_BIN": self.stub_ollama_not_ready()},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("semantic search: skipped (--semantic-search no)", result.stdout)

    def test_semantic_search_yes_when_already_ready_is_a_no_op_log_line(self):
        result = self.run_install(
            "--metadata-location", "externals", "--defaults", "--semantic-search", "yes",
            env_overrides={"OLLAMA_BIN": self.stub_ollama_ready()},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("semantic search: Ollama already set up", result.stdout)

    def test_semantic_search_yes_installs_when_not_ready(self):
        result = self.run_install(
            "--metadata-location", "externals", "--defaults", "--semantic-search", "yes",
            env_overrides={"OLLAMA_BIN": self.stub_ollama_ready_only_after_pull()},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ollama: ready", result.stdout)

    def test_dry_run_never_prompts_or_installs_even_when_not_ready(self):
        result = self.run_install(
            "check", "--metadata-location", "externals",
            env_overrides={"OLLAMA_BIN": self.stub_ollama_not_ready()},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("semantic search", result.stdout)


if __name__ == "__main__":
    unittest.main()
