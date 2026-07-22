from __future__ import annotations
import json, re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def fail(msg): print('[FAIL]',msg); raise SystemExit(1)
def main():
    version=json.loads((ROOT/'version.json').read_text(encoding='utf-8'))['version']
    required=['HUONG_DAN_SU_DUNG_NHANH.txt','THONG_TIN_PHAT_HANH.txt','installer/ANTU_POS_Setup.iss','build_release.bat','build_installer.bat','tools/make_release_manifest.py']
    missing=[x for x in required if not (ROOT/x).exists()]
    if missing: fail('Thiếu file: '+', '.join(missing))
    iss=(ROOT/'installer/ANTU_POS_Setup.iss').read_text(encoding='utf-8')
    checks={
      f'MyAppVersion "{version}"':'version installer chưa đồng bộ',
      'UsePreviousAppDir=yes':'installer chưa hỗ trợ nâng cấp tại chỗ',
      'CloseApplications=yes':'installer chưa yêu cầu đóng ứng dụng',
      '{localappdata}\\AN TU POS':'thiếu cấu hình giữ dữ liệu AppData',
      'InitializeUninstall':'thiếu kiểm tra trước khi gỡ',
      'HUONG_DAN_SU_DUNG_NHANH.txt':'thiếu hướng dẫn trong bộ cài',
    }
    for token,msg in checks.items():
        if token not in iss: fail(msg)
    block=iss.split('[UninstallDelete]',1)[-1]
    active='\n'.join(line for line in block.splitlines() if line.strip() and not line.lstrip().startswith(';'))
    if re.search(r'(?:Name|Type):.*\{localappdata\}',active,re.I): fail('Không được xóa AppData khi uninstall')
    br=(ROOT/'build_release.bat').read_text(encoding='utf-8')
    if 'make_release_manifest.py' not in br or f'ANTU_POS_Professional_v{version}_Update.zip' not in br: fail('build_release chưa tạo manifest/gói đúng tên')
    print('=== INSTALLER RELEASE CHECK PASS ===')
if __name__=='__main__': main()
