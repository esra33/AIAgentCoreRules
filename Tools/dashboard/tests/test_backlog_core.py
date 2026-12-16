"""backlog_core.py's file-format logic against small synthetic fixture trees (never the real repo).

    python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parents[1]
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import backlog_core  # noqa: E402


class BacklogCoreTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def write_item(self, filename, status='Open', body='## Problem\nSomething.\n'):
        self.write(f'Backlog/{filename}', (
            '# ' + filename.split('_', 1)[1].removesuffix('.md').replace('-', ' ').title() + '\n\n'
            '- **Priority:** High\n- **Effort:** Small\n- **Lane:** small_task\n'
            f'- **Status:** {status}\n\n{body}'
        ))

    def test_create_item_writes_next_numbered_file_with_open_status(self):
        self.write_item('0001_existing.md')
        item = backlog_core.create_item(
            self.root, 'New Idea', 'Do the thing.', 'Medium', 'Small', 'small_task')
        self.assertEqual(item['filename'], '0002_new-idea.md')
        self.assertEqual(item['status'], 'Open')
        self.assertFalse(item['closed'])
        self.assertIn('Do the thing.', item['source'])

    def test_create_item_rejects_missing_fields_and_bad_enum_values(self):
        with self.assertRaises(ValueError):
            backlog_core.create_item(self.root, '', 'desc', 'High', 'Small', 'small_task')
        with self.assertRaises(ValueError):
            backlog_core.create_item(self.root, 'Title', '', 'High', 'Small', 'small_task')
        with self.assertRaises(ValueError):
            backlog_core.create_item(self.root, 'Title', 'desc', 'Urgent', 'Small', 'small_task')

    def test_disregard_item_marks_status_skipped_and_keeps_body(self):
        self.write_item('0001_idea.md', status='Open', body='## Problem\nKeep this text.\n')
        item = backlog_core.disregard_item(self.root, '0001_idea.md')
        self.assertEqual(item['status'], 'Skipped')
        self.assertTrue(item['closed'])
        self.assertIn('Keep this text.', item['source'])

    def test_disregard_item_rejects_an_already_closed_item(self):
        self.write_item('0001_idea.md', status='Resolved')
        with self.assertRaises(ValueError):
            backlog_core.disregard_item(self.root, '0001_idea.md')

    def test_remove_item_requires_skipped_status_first(self):
        self.write_item('0001_idea.md', status='Open')
        with self.assertRaises(ValueError):
            backlog_core.remove_item(self.root, '0001_idea.md')
        self.assertTrue((self.root / 'Backlog' / '0001_idea.md').exists())

    def test_remove_item_deletes_a_skipped_item(self):
        self.write_item('0001_idea.md', status='Skipped')
        result = backlog_core.remove_item(self.root, '0001_idea.md')
        self.assertEqual(result['filename'], '0001_idea.md')
        self.assertFalse((self.root / 'Backlog' / '0001_idea.md').exists())

    def test_read_item_rejects_unknown_filename_shapes(self):
        with self.assertRaises(ValueError):
            backlog_core.read_item(self.root, '../../etc/passwd')
        with self.assertRaises(ValueError):
            backlog_core.read_item(self.root, 'not-a-backlog-item.md')


if __name__ == '__main__':
    unittest.main()
