from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.updater import validate_manifest


def main() -> int:
    parser = argparse.ArgumentParser(description='Kiểm tra máy chủ cập nhật AN TU POS production')
    parser.add_argument('--manifest-url', required=True)
    parser.add_argument('--timeout', type=int, default=20)
    parser.add_argument('--allow-http', action='store_true')
    parser.add_argument('--skip-package-download', action='store_true')
    args = parser.parse_args()

    parsed = urlparse(args.manifest_url)
    if parsed.scheme != 'https' and not args.allow_http:
        print('[FAIL] Manifest production phải dùng HTTPS.')
        return 1
    request = urllib.request.Request(args.manifest_url, headers={'Cache-Control': 'no-cache', 'User-Agent': 'ANTU-POS-Update-Check/3.1.3'})
    with urllib.request.urlopen(request, timeout=args.timeout) as response:
        content_type = response.headers.get('Content-Type', '')
        raw = response.read()
        if response.status != 200:
            raise RuntimeError(f'Manifest HTTP {response.status}')
    try:
        manifest = validate_manifest(json.loads(raw.decode('utf-8')))
    except Exception as exc:
        print('[FAIL] Manifest không hợp lệ:', exc)
        return 1
    print('[OK] Manifest:', manifest['version'], manifest['channel'])
    print('[OK] Package URL:', manifest['package_url'])
    if 'json' not in content_type.lower():
        print('[WARN] Content-Type manifest không phải application/json:', content_type)

    package_parsed = urlparse(manifest['package_url'])
    if package_parsed.scheme != 'https' and not args.allow_http:
        print('[FAIL] Package URL production phải dùng HTTPS.')
        return 1
    if args.skip_package_download:
        print('[OK] Bỏ qua tải package theo yêu cầu.')
        return 0

    h = hashlib.sha256(); total = 0
    request = urllib.request.Request(manifest['package_url'], headers={'User-Agent': 'ANTU-POS-Update-Check/3.1.3'})
    with urllib.request.urlopen(request, timeout=args.timeout) as response:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk: break
            total += len(chunk); h.update(chunk)
    if h.hexdigest().lower() != manifest['sha256'].lower():
        print('[FAIL] SHA256 package không khớp manifest.')
        return 1
    expected_size = int(manifest.get('size_bytes') or 0)
    if expected_size and total != expected_size:
        print(f'[FAIL] Dung lượng package không khớp: {total} != {expected_size}')
        return 1
    print(f'[OK] Package {total:,} bytes, SHA256 hợp lệ')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
