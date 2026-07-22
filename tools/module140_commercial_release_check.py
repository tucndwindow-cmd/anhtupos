from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = json.loads((ROOT/'version.json').read_text(encoding='utf-8')).get('version','')

def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)

def main() -> int:
    info=json.loads((ROOT/'version.json').read_text(encoding='utf-8'))
    manifest=json.loads((ROOT/'update_manifest_sample.json').read_text(encoding='utf-8'))
    require(info.get('version')==VERSION, 'version.json không khớp phiên bản hiện tại')
    require(str(info.get('module', '')).startswith('Module'), 'module không hợp lệ')
    require(manifest.get('version')==VERSION, 'manifest chưa đồng bộ phiên bản hiện tại')
    require(manifest.get('channel')=='stable', 'manifest phải dùng stable channel')
    expected_update=f'ANTU_POS_Professional_v{VERSION}_Update.zip'
    expected_setup=f'ANTU_POS_Setup_v{VERSION}.exe'
    for name in ('build_release.bat','build_installer.bat','build_final_release.bat'):
        text=(ROOT/name).read_text(encoding='utf-8',errors='ignore')
        require((expected_update if name=='build_release.bat' else expected_setup) in text, f'{name} sai tên output')
    iss=(ROOT/'installer'/'ANTU_POS_Setup.iss').read_text(encoding='utf-8',errors='ignore')
    for token in (f'#define MyAppVersion "{VERSION}"',f'OutputBaseFilename=ANTU_POS_Setup_v{VERSION}',f'VersionInfoVersion={VERSION}'):
        require(token in iss, f'Installer thiếu {token}')
    forbidden=['ANTU_POS_Professional_v3.0.5_Update.zip','ANTU_POS_Setup_v3.0.5.exe','#define MyAppVersion "3.0.5"']
    texts='\n'.join(p.read_text(encoding='utf-8',errors='ignore') for p in [ROOT/'build_release.bat',ROOT/'build_installer.bat',ROOT/'build_final_release.bat',ROOT/'installer'/'ANTU_POS_Setup.iss'])
    for token in forbidden: require(token not in texts, f'Còn metadata cũ: {token}')
    print('MODULE140_COMMERCIAL_RELEASE_CHECK_PASS')
    return 0

if __name__=='__main__': raise SystemExit(main())
