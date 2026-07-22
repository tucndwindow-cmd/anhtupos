from __future__ import annotations
import json, re, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def fail(msg):
    print('[FAIL]',msg); raise SystemExit(1)
def ok(msg): print('[OK]',msg)

def main():
    info=json.loads((ROOT/'version.json').read_text(encoding='utf-8'))
    if info.get('version')!='3.1.6': fail('version.json phải là 3.1.6')
    module=str(info.get('module',''))
    if not re.fullmatch(r'Module\d+', module): fail('module không hợp lệ: '+module)
    required=[
      'MODULE87_PRODUCTION_RELEASE_2_1_0.txt','CHECKLIST_PRODUCTION_RELEASE_2_1_0.txt',
      'HUONG_DAN_SU_DUNG_NHANH.txt','THONG_TIN_PHAT_HANH.txt','version.json',
      'installer/ANTU_POS_Setup.iss','build_release.bat','build_installer.bat',
      'update_manifest_sample.json','tools/windows_installer_rc_test.ps1'
    ]
    for rel in required:
        if not (ROOT/rel).exists(): fail('Thiếu '+rel)
    iss=(ROOT/'installer/ANTU_POS_Setup.iss').read_text(encoding='utf-8',errors='ignore')
    for token in ['MyAppVersion "3.1.6"','OutputBaseFilename=ANTU_POS_Setup_v3.1.6','{C85F4444-8B8F-4A86-9B80-A17A50F05286}']:
        if token not in iss: fail('Installer thiếu '+token)
    build=(ROOT/'build_release.bat').read_text(encoding='utf-8',errors='ignore')
    for token in ['ANTU_POS_Professional_v3.1.6_Update.zip','latest_v3.1.6.json']:
        if token not in build: fail('Build release thiếu '+token)
    manifest=json.loads((ROOT/'update_manifest_sample.json').read_text(encoding='utf-8'))
    if manifest.get('version')!='3.1.6' or manifest.get('channel')!='stable': fail('Manifest không đúng stable/3.1.6')
    if not str(manifest.get('package_url','')).startswith('https://'): fail('Package URL mẫu phải dùng HTTPS')
    forbidden=['2.0.86','Module86_v2.0.86','ANTU_POS_Setup_Module86']
    active=['version.json','installer/ANTU_POS_Setup.iss','build_release.bat','build_installer.bat','update_manifest_sample.json','THONG_TIN_PHAT_HANH.txt']
    for rel in active:
        text=(ROOT/rel).read_text(encoding='utf-8',errors='ignore')
        for old in forbidden:
            if old in text: fail(f'{rel} còn metadata cũ: {old}')
    ok('Production metadata 3.1.6 đồng bộ')
    ok('Installer giữ AppId ổn định')
    ok('Gói update/manifest/checklist đầy đủ')
    print('=== PRODUCTION RELEASE CHECK PASS ===')
if __name__=='__main__': main()
