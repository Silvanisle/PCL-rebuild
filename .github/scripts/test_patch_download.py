"""Regression tests for the download-only customization (no network required)."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('patch_download.py')
FILES = {
    'FormMain.xaml.vb': 'If Not HasDeveloperKey AndAlso ex.Message = "PCL 不再提供 MC 下载功能，非常抱歉 qwq……" Then\n',
    'Pages/PageDownload/PageDownloadInstall.xaml.vb': 'If Not HasDeveloperKey Then\n',
    'Pages/PageDownload/PageDownloadModify.vb': 'CardMinecraft.Visibility = If(Not HasDeveloperKey, Visibility.Collapsed, Visibility.Visible)\n',
    'Pages/PageDownload/Resource/PageDownloadCompDetail.xaml.vb': 'If HasDeveloperKey AndAlso TargetResourceType = ResourceTypes.ModPack Then\n',
    'Modules/Minecraft/ModModpack.vb': 'If Not HasDeveloperKey Then\nIf Not HasDeveloperKey Then Throw New Exception("PCL 不再提供 MC 下载功能，非常抱歉 qwq……")\n',
}


class DownloadPatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get('TMPDIR'))
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / 'Plain Craft Launcher 2'
        secret = self.source / 'Modules/ModSecret.vb'
        secret.parent.mkdir(parents=True)
        secret.write_text('Friend Module ModSecret\n    Public Const HasDeveloperKey As Boolean = False\nEnd Module\n', encoding='utf-8-sig')
        for name, text in FILES.items():
            p = self.source / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding='utf-8-sig')

    def run_patch(self):
        return subprocess.run([sys.executable, str(SCRIPT)], cwd=self.root, capture_output=True, text=True, encoding='utf-8')

    def test_modern_downloads_enabled_without_developer_privileges(self):
        result = self.run_patch()
        self.assertEqual(result.returncode, 0, result.stderr)
        secret = (self.source / 'Modules/ModSecret.vb').read_text(encoding='utf-8-sig')
        self.assertIn('Public Const HasDeveloperKey As Boolean = False', secret)
        self.assertIn('Public Const RestrictMcDownload As Boolean = False', secret)
        for name in FILES:
            text = (self.source / name).read_text(encoding='utf-8-sig')
            self.assertNotIn('HasDeveloperKey', text)
            self.assertIn('RestrictMcDownload', text)

    def test_patch_is_byte_idempotent(self):
        self.assertEqual(self.run_patch().returncode, 0)
        before = {p: p.read_bytes() for p in self.source.rglob('*.vb')}
        result = self.run_patch()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, {p: p.read_bytes() for p in self.source.rglob('*.vb')})

    def test_legacy_constant_is_supported(self):
        secret = self.source / 'Modules/ModSecret.vb'
        secret.write_text('Friend Module ModSecret\nPublic Const RestrictMcDownload As Boolean = True\nEnd Module\n', encoding='utf-8-sig')
        for name, text in FILES.items():
            (self.source / name).write_text(text.replace('Not HasDeveloperKey', 'RestrictMcDownload').replace('HasDeveloperKey', 'Not RestrictMcDownload'), encoding='utf-8-sig')
        result = self.run_patch()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('RestrictMcDownload As Boolean = False', secret.read_text(encoding='utf-8-sig'))

    def test_unknown_gate_fails_without_partial_writes(self):
        path = self.source / 'Modules/Minecraft/ModModpack.vb'
        path.write_text('If SomeNewGate Then\n', encoding='utf-8-sig')
        before = {p: p.read_bytes() for p in self.source.rglob('*.vb')}
        result = self.run_patch()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('no recognized download gate', result.stderr)
        self.assertEqual(before, {p: p.read_bytes() for p in self.source.rglob('*.vb')})

    def test_developer_privileges_must_stay_disabled(self):
        path = self.source / 'Modules/ModSecret.vb'
        path.write_text('Public Const HasDeveloperKey As Boolean = True\n', encoding='utf-8-sig')
        result = self.run_patch()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('refusing to enable developer privileges', result.stderr)


if __name__ == '__main__':
    unittest.main()
