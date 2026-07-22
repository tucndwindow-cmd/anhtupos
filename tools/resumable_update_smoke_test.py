from __future__ import annotations
import hashlib, json, os, tempfile, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
import sys
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
os.environ['LOCALAPPDATA']=tempfile.mkdtemp(prefix='antu78_appdata_')
from core.updater import validate_manifest, validate_update_package, install_package_now, rollback_program_files, read_json, UPDATE_STATE_FILE

def sha(p:Path)->str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main()->int:
    root=Path(tempfile.mkdtemp(prefix='antu78_'))
    target=root/'program'; target.mkdir()
    (target/'version.json').write_text('{"version":"2.0.77"}',encoding='utf-8')
    (target/'keep.txt').write_text('old',encoding='utf-8')
    pkg=root/'update.zip'
    with zipfile.ZipFile(pkg,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('AN TU POS/version.json',json.dumps({'version':'2.0.78'}))
        z.writestr('AN TU POS/keep.txt','new')
    m=validate_manifest({'app':'AN TU POS','channel':'stable','version':'2.0.78','package_url':str(pkg),'sha256':sha(pkg)})
    validate_update_package(pkg,m)
    install_package_now(pkg,target,m)
    state=read_json(UPDATE_STATE_FILE,{})
    assert state.get('stage')=='installed_waiting_startup'
    assert (target/'keep.txt').read_text(encoding='utf-8')=='new'
    backup=Path(state['program_backup'])
    rollback_program_files(backup,target)
    assert (target/'keep.txt').read_text(encoding='utf-8')=='old'
    print('=== RESUMABLE UPDATE SMOKE TEST PASS ===')
    return 0
if __name__=='__main__': raise SystemExit(main())
