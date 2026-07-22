from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parents[1]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def validate_base_url(value: str, allow_http: bool = False) -> str:
    value = value.strip().rstrip('/') + '/'
    parsed = urlparse(value)
    if parsed.scheme not in ({'http', 'https'} if allow_http else {'https'}):
        raise ValueError('URL production phải dùng HTTPS. Chỉ dùng --allow-http cho máy chủ thử nghiệm nội bộ.')
    if not parsed.netloc:
        raise ValueError('URL máy chủ không hợp lệ.')
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description='Chuẩn bị thư mục triển khai máy chủ cập nhật AN TU POS')
    parser.add_argument('--package', required=True, help='Gói ZIP đã build')
    parser.add_argument('--base-url', required=True, help='URL thư mục public, ví dụ https://updates.example.com/antu-pos/stable/')
    parser.add_argument('--out-dir', default='release/update_server/stable')
    parser.add_argument('--channel', default='stable', choices=['stable', 'beta'])
    parser.add_argument('--required', action='store_true')
    parser.add_argument('--notes', default='', help='Ghi chú ngăn cách bằng dấu |')
    parser.add_argument('--allow-http', action='store_true', help='Chỉ dành cho localhost/LAN test')
    args = parser.parse_args()

    package = Path(args.package).resolve()
    if not package.is_file() or package.suffix.lower() != '.zip':
        raise FileNotFoundError(f'Không tìm thấy gói ZIP: {package}')

    version_info = json.loads((ROOT / 'version.json').read_text(encoding='utf-8'))
    version = str(version_info['version'])
    base_url = validate_base_url(args.base_url, args.allow_http)
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    target_package = out_dir / package.name
    shutil.copy2(package, target_package)
    digest = sha256_file(target_package)
    package_url = urljoin(base_url, target_package.name)
    notes = [x.strip() for x in args.notes.split('|') if x.strip()] or list(version_info.get('notes', []))
    manifest = {
        'app': 'AN TU POS',
        'channel': args.channel,
        'version': version,
        'release_name': version_info.get('release_name', ''),
        'package_url': package_url,
        'sha256': digest,
        'size_bytes': target_package.stat().st_size,
        'required': bool(args.required),
        'published_at': datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds'),
        'notes': notes,
    }
    for name in ('latest.json', f'update_manifest_v{version}.json'):
        (out_dir / name).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (out_dir / f'{target_package.name}.sha256').write_text(f'{digest}  {target_package.name}\n', encoding='utf-8')

    client_config = {
        'enabled': True,
        'manifest_url': urljoin(base_url, 'latest.json'),
        'manifest_urls': [urljoin(base_url, 'latest.json')],
        'channel': args.channel,
        'check_on_start': True,
        'timeout_seconds': 15,
        'resume_download': True,
        'keep_program_backups': 3,
        'require_https': not args.allow_http,
    }
    (out_dir / 'update_config.production.json').write_text(
        json.dumps(client_config, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    print('[OK] Thư mục deploy:', out_dir)
    print('[OK] Manifest:', out_dir / 'latest.json')
    print('[OK] Package URL:', package_url)
    print('[OK] SHA256:', digest)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
