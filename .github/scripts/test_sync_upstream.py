"""Exercise merge-conflict handling with real local Git repositories."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('sync_upstream.py')
SECRET = 'Plain Craft Launcher 2/Modules/ModSecret.vb'
ARCHIVE = '最新正式版.zip'


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get('TMPDIR'))
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.git('init', '-b', 'main')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'user.email', 'test@example.invalid')
        for name in [SECRET, ARCHIVE, 'unrelated.txt']:
            self.write(name, 'base\n')
        self.git('add', '.')
        self.git('commit', '-m', 'base')
        self.git('checkout', '-b', 'upstream')
        self.write(SECRET, 'upstream download gate\n')
        self.write(ARCHIVE, 'upstream archive\n')
        self.write('unrelated.txt', 'upstream unrelated\n')
        self.git('add', '.')
        self.git('commit', '-m', 'upstream')
        self.git('checkout', 'main')
        self.write(SECRET, 'custom download gate\n')
        self.git('rm', '--', ARCHIVE)
        self.git('add', '.')
        self.git('commit', '-m', 'customization')

    def git(self, *args):
        return subprocess.run(['git', *args], cwd=self.root, check=True, capture_output=True, text=True, encoding='utf-8').stdout

    def write(self, name, text):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding='utf-8')

    def test_known_conflicts_use_upstream_and_keep_merge_uncommitted(self):
        r = subprocess.run([sys.executable, str(SCRIPT), 'upstream'], cwd=self.root, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.root / SECRET).read_text(), 'upstream download gate\n')
        self.assertEqual((self.root / ARCHIVE).read_text(), 'upstream archive\n')
        self.assertEqual(self.git('diff', '--name-only', '--diff-filter=U'), '')
        self.assertTrue((self.root / '.git/MERGE_HEAD').exists())
        self.git('commit', '-m', 'sync plus patches')
        self.assertEqual(len(self.git('rev-list', '--parents', '-n', '1', 'HEAD').split()), 3)

    def test_unexpected_conflict_fails_closed(self):
        self.write('unrelated.txt', 'custom unrelated\n')
        self.git('add', '.')
        self.git('commit', '-m', 'unrelated customization')
        r = subprocess.run([sys.executable, str(SCRIPT), 'upstream'], cwd=self.root, capture_output=True, text=True, encoding='utf-8')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('Unexpected upstream conflicts', r.stderr)
        self.assertIn('unrelated.txt', self.git('diff', '--name-only', '--diff-filter=U'))


if __name__ == '__main__':
    unittest.main()
