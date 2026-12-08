#!/usr/bin/env python3
"""Build the English-only final-project submission ZIP and its checksums."""
from pathlib import Path
import hashlib
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = 'EscapeTogether-Final.zip'
EXCLUDE_DIRS = {'.git', '.venv', '__pycache__', 'node_modules', 'state'}
EXCLUDE_FILES = {NAME, NAME + '.sha256', 'calibration.json', 'camera-calibration.json'}
HAN = re.compile('[\u3400-\u9fff\uf900-\ufaff\U00020000-\U000323af]')
BINARY = {'.png', '.jpg', '.jpeg', '.webp', '.gif', '.pdf', '.woff', '.woff2', '.mp4'}


def sources():
    try:
        result = subprocess.run(['git', '-C', str(ROOT), 'ls-files', '-z', '--', '.'],
                                check=True, capture_output=True)
        paths = [ROOT / name for name in result.stdout.decode().split('\0') if name]
    except (OSError, subprocess.CalledProcessError):
        paths = list(ROOT.rglob('*'))
    return sorted(p for p in paths if p.is_file()
                  and not set(p.relative_to(ROOT).parts) & EXCLUDE_DIRS
                  and p.name not in EXCLUDE_FILES
                  and p.suffix.lower() not in {'.zip', '.pyc', '.wav', '.task'})


def build():
    files = sources()
    entries = []
    for path in files:
        name = 'final-project/' + path.relative_to(ROOT).as_posix()
        if HAN.search(name):
            raise ValueError('Chinese characters in filename: ' + name)
        data = path.read_bytes()
        if path.suffix.lower() not in BINARY:
            text = data.decode('utf-8')
            if HAN.search(text):
                raise ValueError('Chinese characters in text: ' + name)
        entries.append((name, data, path.suffix == '.sh'))
    manifest = ''.join(hashlib.sha256(data).hexdigest() + '  ' + name + '\n'
                       for name, data, _ in entries).encode()
    entries.append(('MANIFEST.sha256', manifest, False))
    target = ROOT / NAME
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, data, executable in entries:
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 7, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = (0o100755 if executable else 0o100644) << 16
            bundle.writestr(info, data)
    with zipfile.ZipFile(target) as bundle:
        assert bundle.testzip() is None
        for name, data, _ in entries:
            assert bundle.read(name) == data
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    target.with_name(NAME + '.sha256').write_text(digest + '  ' + NAME + '\n', encoding='ascii')
    print('English-only scan passed for all packaged text and filenames.')
    print('ZIP contents verified:', len(entries), 'entries;', target.stat().st_size, 'bytes')
    print('SHA-256:', digest)


if __name__ == '__main__':
    build()
