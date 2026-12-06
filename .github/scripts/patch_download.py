"""Enable MC downloads without enabling developer privileges; fail closed on drift."""
from pathlib import Path
import re

SOURCE = Path('Plain Craft Launcher 2')
# Only these download-specific gates may be detached from HasDeveloperKey.
GATES = {
    'FormMain.xaml.vb': 1,
    'Pages/PageDownload/PageDownloadInstall.xaml.vb': 1,
    'Pages/PageDownload/PageDownloadModify.vb': 1,
    'Pages/PageDownload/Resource/PageDownloadCompDetail.xaml.vb': 1,
    'Modules/Minecraft/ModModpack.vb': 2,
}


def main():
    secret = SOURCE / 'Modules/ModSecret.vb'
    text = secret.read_text(encoding='utf-8-sig')
    constant = r'(?m)^([ \t]*)Public Const RestrictMcDownload As Boolean = (True|False)[ \t]*$'
    has_old_constant = bool(re.search(constant, text))
    updates = {}
    for name, expected in GATES.items():
        path = SOURCE / name
        content = path.read_text(encoding='utf-8-sig')
        count = len(re.findall(r'\bHasDeveloperKey\b', content))
        if count:
            if count != expected:
                raise SystemExit(f'{name}: expected {expected} download gates, found {count}; review upstream changes.')
            if name == 'FormMain.xaml.vb' and 'PCL 不再提供 MC 下载功能' not in content:
                raise SystemExit('Download error handler changed; refusing to patch.')
            content = re.sub(r'\bNot HasDeveloperKey\b', 'RestrictMcDownload', content)
            content = re.sub(r'\bHasDeveloperKey\b', 'Not RestrictMcDownload', content)
            updates[path] = content
        elif 'RestrictMcDownload' not in content:
            raise SystemExit(f'{name}: no recognized download gate; review upstream changes.')
    if has_old_constant:
        if len(re.findall(constant, text)) != 1:
            raise SystemExit('Duplicate RestrictMcDownload declarations.')
        text = re.sub(constant, r'\1Public Const RestrictMcDownload As Boolean = False', text)
    else:
        anchor = 'Public Const HasDeveloperKey As Boolean = False'
        if text.count(anchor) != 1:
            raise SystemExit('Expected one disabled developer-key constant; refusing to enable developer privileges.')
        text = text.replace(anchor, anchor + '\n    Public Const RestrictMcDownload As Boolean = False', 1)
    updates[secret] = text
    # Validate everything before writing anything. Preserve BOM and source newline style.
    for path, content in updates.items():
        raw = path.read_bytes()
        newline = '\r\n' if b'\r\n' in raw else '\n'
        path.write_bytes(b'\xef\xbb\xbf' + content.replace('\n', newline).encode('utf-8'))
    print('MC download gates enabled; developer-key privileges unchanged.')


if __name__ == '__main__':
    main()
