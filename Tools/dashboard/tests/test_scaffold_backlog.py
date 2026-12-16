"""scaffold_backlog.py's copy behavior against scratch target directories (never the real repo).

    python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parents[1]
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import scaffold_backlog  # noqa: E402


class ScaffoldBacklogTests(unittest.TestCase):
    def setUp(self):
        self.target = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.target)

    def test_fresh_target_writes_core_module_and_recipes(self):
        written = scaffold_backlog.scaffold(self.target)
        names = {path.name for path in written}
        self.assertEqual(names, {'backlog_core.py', 'same_origin_check.py', 'backlog_add_fields.py'})
        for path in written:
            self.assertTrue(path.is_file())

    def test_copied_core_module_matches_source_verbatim(self):
        scaffold_backlog.scaffold(self.target)
        copied = (self.target / 'backlog_core.py').read_text(encoding='utf-8')
        source = scaffold_backlog.CORE_SOURCE.read_text(encoding='utf-8')
        self.assertEqual(copied, source)

    def test_existing_file_collision_refuses_and_writes_nothing(self):
        (self.target / 'backlog_core.py').write_text('# a customization the engineer made\n')
        with self.assertRaises(FileExistsError):
            scaffold_backlog.scaffold(self.target)
        self.assertEqual(
            (self.target / 'backlog_core.py').read_text(encoding='utf-8'),
            '# a customization the engineer made\n')
        self.assertFalse((self.target / 'same_origin_check.py').exists())
        self.assertFalse((self.target / 'backlog_add_fields.py').exists())

    def test_copied_core_module_runs_standalone_with_no_repo_sys_path_reference(self):
        scaffold_backlog.scaffold(self.target)
        (self.target / 'Backlog').mkdir()
        script = (
            "import sys; sys.path.insert(0, %r)\n"
            "import backlog_core\n"
            "from pathlib import Path\n"
            "item = backlog_core.create_item(Path(%r), 'Standalone Idea', 'Does it run?', "
            "'Medium', 'Small', 'small_task')\n"
            "print(item['filename'])\n"
            "print(backlog_core.read_item(Path(%r), item['filename'])['status'])\n"
        ) % (str(self.target), str(self.target), str(self.target))
        result = subprocess.run(
            [sys.executable, '-c', script], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('0001_standalone-idea.md', result.stdout)
        self.assertIn('Open', result.stdout)
        self.assertNotIn(str(TOOL_DIR), result.stdout)

    def test_cli_main_refuses_collision_with_nonzero_exit(self):
        (self.target / 'same_origin_check.py').write_text('# existing\n')
        exit_code = scaffold_backlog.main([str(self.target)])
        self.assertEqual(exit_code, 1)
        self.assertFalse((self.target / 'backlog_core.py').exists())


if __name__ == '__main__':
    unittest.main()
