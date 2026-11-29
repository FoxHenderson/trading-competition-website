"""Rebuild the bundled participant starter ZIP."""
from pathlib import Path
import zipfile

from simulator import BOILERPLATE_FILENAME

ROOT = Path(__file__).resolve().parents[1]


def main():
    target = ROOT / 'resources' / 'downloads'
    target.mkdir(parents=True, exist_ok=True)
    source = ROOT / 'resources' / 'participant-starter'
    # Explicit list prevents local caches, reports, or test files leaking into downloads.
    names = ('examplealgo.py', 'package_submission.py',
             'requirements.txt', 'README.md', 'QUICKSTART.md')
    with zipfile.ZipFile(target / BOILERPLATE_FILENAME, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            info = zipfile.ZipInfo(f'strategy/{name}', date_time=(2026, 11, 29, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (source / name).read_bytes())
    print(f'Built {BOILERPLATE_FILENAME}')


if __name__ == '__main__':
    main()
