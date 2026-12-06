"""Merge upstream; only regenerate the explicitly owned download customizations."""
import subprocess
import sys

OWNED = {
    'Plain Craft Launcher 2/Modules/ModSecret.vb',
    'Plain Craft Launcher 2/FormMain.xaml.vb',
    'Plain Craft Launcher 2/Pages/PageDownload/PageDownloadInstall.xaml.vb',
    'Plain Craft Launcher 2/Pages/PageDownload/PageDownloadModify.vb',
    'Plain Craft Launcher 2/Pages/PageDownload/Resource/PageDownloadCompDetail.xaml.vb',
    'Plain Craft Launcher 2/Modules/Minecraft/ModModpack.vb',
    '最新正式版.zip',
}


def git(*args):
    return subprocess.check_output(['git', *args])


def main(target):
    result = subprocess.run(['git', 'merge', '--no-commit', '--no-ff', target])
    conflicts = git('diff', '--name-only', '--diff-filter=U', '-z').decode('utf-8').strip('\0').split('\0')
    conflicts = [p for p in conflicts if p]
    unexpected = set(conflicts) - OWNED
    if unexpected:
        raise SystemExit('Unexpected upstream conflicts; manual review required: ' + ', '.join(sorted(unexpected)))
    if result.returncode and not conflicts:
        raise SystemExit('Git merge failed without recognized conflicts.')
    for path in conflicts:
        if git('ls-tree', '-z', target, '--', path):
            subprocess.run(['git', 'restore', '--source=' + target, '--staged', '--worktree', '--', path], check=True)
        else:
            subprocess.run(['git', 'rm', '--', path], check=True)
        print('Use upstream version before reapplying download patch: ' + path)
    if git('diff', '--name-only', '--diff-filter=U', '-z'):
        raise SystemExit('Unresolved merge conflicts remain.')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: sync_upstream.py UPSTREAM_COMMIT')
    main(sys.argv[1])
