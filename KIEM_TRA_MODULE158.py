from pathlib import Path
import json, re, sys
root = Path(__file__).resolve().parent
checks = []
def check(name, ok, detail=''):
    checks.append((name, bool(ok), detail))

patch=(root/'mobile_app/android_patch.py').read_text(encoding='utf-8')
yaml=(root/'codemagic.yaml').read_text(encoding='utf-8')
pub=(root/'mobile_app/pubspec.yaml').read_text(encoding='utf-8')
version=json.loads((root/'version.json').read_text(encoding='utf-8'))
check('Không dùng getenv ép null', 'System.getenv("CM_KEYSTORE_PATH")!!' not in patch and 'file(System.getenv("CM_KEYSTORE_PATH"))' not in patch)
check('Có fallback debug signing', 'signingConfigs.getByName("debug")' in patch)
check('Có commercial signing riêng', 'getByName("antuRelease")' in patch)
check('Workflow Beta 158', 'ANTU POS Android Beta 158' in yaml)
check('Workflow Commercial 158', 'ANTU POS Android Commercial Signed 158' in yaml)
check('Build number 31658', '31658000 + CM_BUILD_NUMBER' in yaml)
check('Pubspec 31658', bool(re.search(r'^version:\s*3\.1\.6\+31658$', pub, re.M)))
check('Version Module158', version.get('module') == 'Module158')
for name, ok, detail in checks:
    print(('[OK] ' if ok else '[FAIL] ') + name + ((': '+detail) if detail else ''))
failed=[x for x in checks if not x[1]]
report={'module':158,'passed':len(checks)-len(failed),'failed':len(failed),'checks':[{'name':n,'ok':o,'detail':d} for n,o,d in checks]}
(root/'MODULE158_CHECK_REPORT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
sys.exit(1 if failed else 0)
