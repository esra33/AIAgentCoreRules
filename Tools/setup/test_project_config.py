"""Portable paths, picker and install persistence contracts."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import project_config as config


class ProjectConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.file = self.root / config.CONFIG_NAME
        self.args = argparse.Namespace(dry_run=False, defaults=False, features_dir=None, design_documents_dir=None,
                                       doc_drift_dir=None, documentation_root=None, publishable=None)

    def save(self, **paths):
        value = {'schema_version': 1, 'paths': dict(config.DEFAULT_PATHS, **paths), 'custom': {'keep': True}}
        self.file.write_text(json.dumps(value))
        return value

    def test_legacy_defaults_and_initial_creation_without_tty(self):
        self.assertEqual(config.resolve_path(self.root, 'features', environ={}), self.root / config.DEFAULT_PATHS['features'])
        with mock.patch.object(config.sys.stdin, 'isatty', return_value=False):
            value = config.prepare_install(self.args, self.root)
        config.write_install(value, self.root, False, [])
        self.assertEqual(json.loads(self.file.read_text()), {'schema_version': 1, 'paths': dict(
            config.DEFAULT_PATHS, documentation_roots=config.DEFAULT_DOCUMENTATION_ROOTS), 'publishable': True})

    def test_config_precedence_and_relative_overrides(self):
        self.save(features='Assets/Documentation/Features')
        self.assertEqual(config.resolve_path(self.root, 'features', environ={}), self.root / 'Assets/Documentation/Features')
        self.assertEqual(config.resolve_path(self.root, 'features', environ={'SESSION_FEATURES_ROOT': 'Env'}), self.root / 'Env')
        self.assertEqual(config.resolve_path(self.root, 'features', override='Cli', environ={'SESSION_FEATURES_ROOT': 'Env'}), self.root / 'Cli')

    def test_config_predating_a_newer_path_key_falls_back_to_its_default(self):
        # A real project's ai-agent-core.json written before "doc_drift" existed in
        # DEFAULT_PATHS must keep working -- the missing key defaults rather than erroring.
        self.file.write_text(json.dumps({'schema_version': 1, 'paths': {
            'features': 'Assets/Features', 'design_documents': 'Assets/DesignDocuments',
        }}))
        self.assertEqual(config.resolve_path(self.root, 'doc_drift', environ={}),
                          self.root / config.DEFAULT_PATHS['doc_drift'])

    def test_documentation_roots_default_override_and_resolve(self):
        self.assertEqual(config.resolve_documentation_roots(self.root),
                          [self.root / 'Documentation'])
        self.save(documentation_roots=['Documentation', 'Assets/Scripts'])
        self.assertEqual(config.resolve_documentation_roots(self.root),
                          [self.root / 'Documentation', self.root / 'Assets/Scripts'])
        self.assertEqual(config.resolve_documentation_roots(self.root, overrides=['Elsewhere']),
                          [self.root / 'Elsewhere'])

    def test_config_predating_documentation_roots_falls_back_to_its_default(self):
        self.file.write_text(json.dumps({'schema_version': 1, 'paths': {
            'features': 'Assets/Features', 'design_documents': 'Assets/DesignDocuments',
            'doc_drift': 'Assets/DocDrift',
        }}))
        self.assertEqual(config.resolve_documentation_roots(self.root),
                          [self.root / root for root in config.DEFAULT_DOCUMENTATION_ROOTS])

    def test_invalid_json_version_and_paths_fail_clearly(self):
        self.file.write_text('{')
        with self.assertRaisesRegex(RuntimeError, 'cannot read'):
            config.load_config(self.root)
        for value in [[], {}, {'schema_version': True, 'paths': {}}, {'schema_version': 2, 'paths': {}}]:
            self.file.write_text(json.dumps(value))
            with self.assertRaises(RuntimeError):
                config.load_config(self.root)
        for path in ['', '.', '..', '../Outside', '/tmp/Outside', 'C:/Outside', 'C:\\Outside', 'A/../../Outside', 'Bad\0Path', 12]:
            self.save(features=path)
            with self.subTest(path=path), self.assertRaises(RuntimeError):
                config.load_config(self.root)

    def test_reject_symlink_escape_and_file_target(self):
        (self.root / 'Escape').symlink_to(self.root.parent, target_is_directory=True)
        self.save(features='Escape/Elsewhere')
        with self.assertRaisesRegex(RuntimeError, 'escapes'):
            config.load_config(self.root)
        (self.root / 'File').write_text('data')
        for value in ['File', 'File/Features']:
            self.save(features=value)
            with self.subTest(value=value), self.assertRaisesRegex(RuntimeError, 'not a directory'):
                config.load_config(self.root)

    def test_existing_config_preserved_and_conflicting_flags_rejected(self):
        self.save(features='Assets/Features')
        before = self.file.read_bytes()
        with mock.patch('builtins.input', side_effect=AssertionError('must not prompt')):
            self.assertIsNone(config.prepare_install(self.args, self.root))
        self.assertEqual(self.file.read_bytes(), before)
        self.args.features_dir = 'Different'
        with self.assertRaisesRegex(RuntimeError, 'already defines'):
            config.prepare_install(self.args, self.root)
        self.assertEqual(self.file.read_bytes(), before)

    def test_dry_run_and_defaults_never_open_picker(self):
        for dry_run, defaults in [(True, False), (False, True)]:
            self.args.dry_run, self.args.defaults = dry_run, defaults
            with mock.patch.object(config.sys.stdin, 'isatty', return_value=True), mock.patch('builtins.input', side_effect=AssertionError('must not prompt')):
                value = config.prepare_install(self.args, self.root)
            config.write_install(value, self.root, True, [])
            self.assertFalse(self.file.exists())

    def test_picker_selection_saved_as_relative_and_cancel_writes_nothing(self):
        chosen = self.root / 'Assets/Documentation'
        chosen.mkdir(parents=True)
        result = subprocess.CompletedProcess([], 0, str(chosen) + '\n', '')
        with mock.patch.object(config.sys, 'platform', 'darwin'), mock.patch.object(config.subprocess, 'run', return_value=result):
            self.assertEqual(config.pick_directory(self.root, 'features'), 'Assets/Documentation')
        with mock.patch.object(config.sys.stdin, 'isatty', return_value=True), mock.patch('builtins.input', side_effect=['2', '1', '1', 'y']), mock.patch.object(config, 'pick_directory', return_value='Assets/Documentation'):
            value = config.prepare_install(self.args, self.root)
        self.assertEqual(value['paths']['features'], 'Assets/Documentation')
        self.assertEqual(value['paths']['design_documents'], config.DEFAULT_PATHS['design_documents'])
        self.assertEqual(value['paths']['doc_drift'], config.DEFAULT_PATHS['doc_drift'])
        with mock.patch.object(config.sys, 'platform', 'darwin'), mock.patch.object(config.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')):
            with self.assertRaisesRegex(RuntimeError, 'cancelled'):
                config.pick_directory(self.root, 'features')
        self.assertFalse(self.file.exists())

    def test_picker_unavailable_and_outside_project_have_actionable_errors(self):
        with mock.patch.object(config.sys, 'platform', 'darwin'), mock.patch.object(config.subprocess, 'run', side_effect=OSError('missing')):
            with self.assertRaisesRegex(RuntimeError, '--features-dir'):
                config.pick_directory(self.root, 'features')
        with mock.patch.object(config.sys, 'platform', 'darwin'), mock.patch.object(config.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, str(self.root.parent), '')):
            with self.assertRaisesRegex(RuntimeError, 'inside the project'):
                config.pick_directory(self.root, 'features')

    def test_resolution_does_not_follow_changed_cwd(self):
        self.save(features='Assets/Documentation/Features')
        nested = self.root / 'Nested'
        nested.mkdir()
        result = subprocess.run([sys.executable, '-B', str(Path(config.__file__)), '--project', str(self.root), 'get', 'features'], cwd=nested, capture_output=True, text=True, env=dict(os.environ, SESSION_FEATURES_ROOT=''))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), str(self.root / 'Assets/Documentation/Features'))

    def test_worktree_config_is_local_when_cli_discovers_project(self):
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        self.save(features='MainFeatures')
        subprocess.run(['git', 'add', config.CONFIG_NAME], cwd=self.root, check=True)
        subprocess.run(['git', '-c', 'user.name=Config Test', '-c', 'user.email=config@example.test', 'commit', '-q', '-m', 'fixture'], cwd=self.root, check=True)
        worktree = self.root / 'Checkout'
        subprocess.run(['git', 'worktree', 'add', '-q', '-b', 'fixture-checkout', str(worktree)], cwd=self.root, check=True)
        value = json.loads((worktree / config.CONFIG_NAME).read_text())
        value['paths']['features'] = 'WorktreeFeatures'
        (worktree / config.CONFIG_NAME).write_text(json.dumps(value))
        nested = worktree / 'Nested'
        nested.mkdir()
        environment = dict(os.environ, SESSION_FEATURES_ROOT='', PWD=str(nested))
        result = subprocess.run([sys.executable, '-B', str(Path(config.__file__)), 'get', 'features'], cwd=nested, capture_output=True, text=True, env=environment)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), str(worktree / 'WorktreeFeatures'))
        self.assertEqual(json.loads(self.file.read_text())['paths']['features'], 'MainFeatures')

    def test_publishable_defaults_true_when_absent(self):
        self.assertTrue(config.is_publishable(self.root))
        self.save()
        self.assertTrue(config.is_publishable(self.root))

    def test_publishable_false_is_honored(self):
        value = self.save()
        value['publishable'] = False
        self.file.write_text(json.dumps(value))
        self.assertFalse(config.is_publishable(self.root))

    def test_publishable_must_be_a_boolean(self):
        value = self.save()
        value['publishable'] = 'yes'
        self.file.write_text(json.dumps(value))
        with self.assertRaisesRegex(RuntimeError, 'publishable'):
            config.load_config(self.root)

    def test_new_install_without_tty_defaults_publishable_true(self):
        with mock.patch.object(config.sys.stdin, 'isatty', return_value=False):
            value = config.prepare_install(self.args, self.root)
        self.assertTrue(value['publishable'])
        config.write_install(value, self.root, False, [])
        self.assertTrue(json.loads(self.file.read_text())['publishable'])

    def test_new_install_cli_flag_sets_publishable_non_interactively(self):
        # Supply every documentation-target flag explicitly so only the publishable prompt
        # would fire if the CLI flag were ignored -- the AssertionError proves it was not.
        self.args.features_dir, self.args.design_documents_dir, self.args.doc_drift_dir = config.DEFAULT_PATHS['features'], config.DEFAULT_PATHS['design_documents'], config.DEFAULT_PATHS['doc_drift']
        self.args.publishable = 'no'
        with mock.patch.object(config.sys.stdin, 'isatty', return_value=True), mock.patch('builtins.input', side_effect=AssertionError('must not prompt')):
            value = config.prepare_install(self.args, self.root)
        self.assertFalse(value['publishable'])

    def test_new_install_interactive_prompt_sets_publishable(self):
        # One "1" (keep default) per documentation-target prompt (features, design_documents,
        # doc_drift), then the publishable prompt itself.
        with mock.patch.object(config.sys.stdin, 'isatty', return_value=True), mock.patch('builtins.input', side_effect=['1', '1', '1', 'n']):
            value = config.prepare_install(self.args, self.root)
        self.assertFalse(value['publishable'])

    def save_with_publishable(self, publishable):
        value = self.save()
        value['publishable'] = publishable
        self.file.write_text(json.dumps(value))
        return value

    def test_existing_config_conflicting_publishable_flag_rejected(self):
        self.save_with_publishable(True)
        self.args.publishable = 'no'
        with self.assertRaisesRegex(RuntimeError, 'already defines publishable'):
            config.prepare_install(self.args, self.root)

    def test_existing_config_matching_publishable_flag_does_not_raise(self):
        self.save_with_publishable(True)
        self.args.publishable = 'yes'
        with mock.patch('builtins.input', side_effect=AssertionError('must not prompt')):
            self.assertIsNone(config.prepare_install(self.args, self.root))

    def test_existing_config_predating_publishable_is_not_silently_locked_to_default(self):
        # A config written before "publishable" existed (e.g. TripleMatch3D's real
        # ai-agent-core.json) never recorded a real choice -- re-running install is its only
        # install-time touchpoint, so it must still be asked/settable, not treated as if
        # "already defines publishable" the way an explicit paths.* override would be.
        before = self.save()
        self.assertNotIn('publishable', before)
        self.args.publishable = 'no'
        value = config.prepare_install(self.args, self.root)
        self.assertEqual(value, {'patch_publishable': False})
        config.write_install(value, self.root, False, [])
        written = json.loads(self.file.read_text())
        self.assertFalse(written['publishable'])
        self.assertEqual(written['paths'], before['paths'])
        self.assertEqual(written['custom'], before['custom'])

    def test_existing_config_predating_publishable_prompts_interactively(self):
        self.save()
        with mock.patch.object(config.sys.stdin, 'isatty', return_value=True), mock.patch('builtins.input', side_effect=['n']):
            value = config.prepare_install(self.args, self.root)
        self.assertEqual(value, {'patch_publishable': False})

    def test_existing_config_predating_publishable_defaults_silently_without_tty_or_flag(self):
        before = self.save()
        with mock.patch.object(config.sys.stdin, 'isatty', return_value=False):
            self.assertIsNone(config.prepare_install(self.args, self.root))
        self.assertEqual(json.loads(self.file.read_text()), before)


if __name__ == '__main__':
    unittest.main()
