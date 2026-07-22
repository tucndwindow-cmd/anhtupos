from __future__ import annotations

import hashlib
import http.server
import json
import socketserver
import tempfile
import threading
import zipfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.updater import check_for_update, download_update, validate_manifest
import core.updater as updater



def digest(path: Path) -> str:
    h = hashlib.sha256(); h.update(path.read_bytes()); return h.hexdigest()


def main() -> None:
    old_config = updater.UPDATE_CONFIG_FILE
    old_download = updater.UPDATE_DIR
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        package = base / 'ANTU_POS_V2_Module95_v3.0.0.zip'
        with zipfile.ZipFile(package, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('version.json', json.dumps({'version': '3.0.0'}))
            z.writestr('AN TU POS.exe', b'test')
        manifest = {
            'app': 'AN TU POS', 'channel': 'stable', 'version': '3.0.0',
            'package_url': '', 'sha256': digest(package), 'notes': ['test']
        }
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args): pass
        handler = lambda *a, **kw: Quiet(*a, directory=str(base), **kw)
        with socketserver.TCPServer(('127.0.0.1', 0), handler) as server:
            port = server.server_address[1]
            manifest['package_url'] = f'http://127.0.0.1:{port}/{package.name}'
            (base/'latest.json').write_text(json.dumps(manifest), encoding='utf-8')
            thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
            config = base/'update_config.json'
            config.write_text(json.dumps({
                'enabled': True, 'manifest_url': 'http://127.0.0.1:1/offline.json',
                'manifest_urls': ['http://127.0.0.1:1/offline.json', f'http://127.0.0.1:{port}/latest.json'],
                'channel': 'stable', 'timeout_seconds': 1, 'require_https': False
            }), encoding='utf-8')
            updater.UPDATE_CONFIG_FILE = config
            updater.UPDATE_DIR = base/'downloads'; updater.UPDATE_DIR.mkdir()
            result = check_for_update()
            assert result['available'] and result['latest_version'] == '3.0.0'
            normalized = validate_manifest(result['manifest'], 'stable')
            got = download_update(normalized)
            assert got.exists() and digest(got) == manifest['sha256']
            server.shutdown()
    updater.UPDATE_CONFIG_FILE = old_config
    updater.UPDATE_DIR = old_download
    print('=== UPDATE SERVER SMOKE TEST PASS ===')


if __name__ == '__main__': main()
