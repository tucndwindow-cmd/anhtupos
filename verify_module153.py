from pathlib import Path
import json
root=Path(__file__).resolve().parent
checks={
 'codemagic.yaml': root/'codemagic.yaml',
 'mobile_app/pubspec.yaml': root/'mobile_app'/'pubspec.yaml',
 'version.json': root/'version.json',
 'android_patch.py': root/'mobile_app'/'android_patch.py',
}
failed=False
for name,p in checks.items():
    ok=p.is_file()
    print(('[OK] ' if ok else '[FAIL] ')+name)
    failed |= not ok
text=(root/'codemagic.yaml').read_text(encoding='utf-8')
for token in ['flutter build apk --release','flutter build appbundle --release','$CM_EXPORT_DIR','SHA256SUMS.txt','release_info.json']:
    ok=token in text
    print(('[OK] ' if ok else '[FAIL] ')+token)
    failed |= not ok
v=json.loads((root/'version.json').read_text(encoding='utf-8'))
ok=v.get('module')=='Module153'
print(('[OK] ' if ok else '[FAIL] ')+'version module = Module153')
failed |= not ok
raise SystemExit(1 if failed else 0)
