from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description='Tao update manifest cho AN TU POS')
    parser.add_argument('--version', required=True, help='Vi du: 2.0.24')
    parser.add_argument('--package', required=True, help='Duong dan file zip update')
    parser.add_argument('--url', required=True, help='Link tai file zip update')
    parser.add_argument('--out', default='release/update_manifest.json', help='File manifest dau ra')
    parser.add_argument('--channel', default='stable')
    parser.add_argument('--notes', default='', help='Ghi chu ngan, ngan cach bang dau |')
    args = parser.parse_args()

    package = Path(args.package)
    if not package.exists():
        raise FileNotFoundError(package)

    notes = [x.strip() for x in args.notes.split('|') if x.strip()]
    manifest = {
        'app': 'AN TU POS',
        'channel': args.channel,
        'version': args.version,
        'package_url': args.url,
        'sha256': sha256_file(package),
        'required': False,
        'published_at': datetime.now().isoformat(timespec='seconds'),
        'notes': notes,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f'Da tao manifest: {out}')
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
