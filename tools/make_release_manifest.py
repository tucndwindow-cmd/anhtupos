from __future__ import annotations
import hashlib, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def sha256(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()

def main() -> int:
    if len(sys.argv)!=3:
        print('Usage: make_release_manifest.py <package.zip> <output.json>'); return 2
    package=Path(sys.argv[1]).resolve(); out=Path(sys.argv[2]).resolve()
    if not package.is_file(): print('[FAIL] Package not found:',package); return 1
    version=json.loads((ROOT/'version.json').read_text(encoding='utf-8'))
    sample=json.loads((ROOT/'update_manifest_sample.json').read_text(encoding='utf-8'))
    sample.update({'version':version['version'],'release_name':version['release_name'],'package_url':package.name,'sha256':sha256(package),'size_bytes':package.stat().st_size})
    out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(sample,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (out.with_suffix(out.suffix+'.sha256')).write_text(f"{sample['sha256']}  {package.name}\n",encoding='utf-8')
    print('[OK] Manifest:',out); return 0
if __name__=='__main__': raise SystemExit(main())
