"""Snapshot read-only, streamed ZIP; rejects changing files and skips symlinks."""
import argparse, hashlib, json, os, sys, tempfile, zipfile
from datetime import datetime
from pathlib import Path
EXCLUDED={'.git','target','backups','dist','node_modules','__pycache__','.venv','.studio','.cache','vendor','build'}

def snapshot(project,destination):
    root=Path(project).resolve(); dest=Path(destination).resolve()
    if not root.is_dir() or dest==root or dest in root.parents or root in dest.parents and dest.name in ('assets','simcore','host_renderer'): raise ValueError('Destino inseguro')
    dest.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S'); final=dest/f'{root.name}_{stamp}.zip'; k=0
    while final.exists(): k+=1;final=dest/f'{root.name}_{stamp}_{k:02d}.zip'
    fd,tmp=tempfile.mkstemp(dir=dest,prefix='.snapshot-',suffix='.partial');os.close(fd)
    records={}; skipped=[]
    try:
        with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3,allowZip64=True) as z:
            for base,dirs,files in os.walk(root,followlinks=False):
                base=Path(base); dirs[:]=sorted(d for d in dirs if d not in EXCLUDED and not (base/d).is_symlink() and (base/d).resolve()!=dest)
                for f in sorted(files):
                    path=base/f; rel=path.relative_to(root).as_posix()
                    if path.is_symlink() or not path.is_file() or path.resolve()==Path(tmp).resolve() or path.suffix in ('.partial','.pyc'): skipped.append(rel);continue
                    if dest in path.resolve().parents: continue
                    before=path.stat(); digest=hashlib.sha256(); length=0
                    with path.open('rb') as src,z.open('project/'+rel,'w',force_zip64=True) as out:
                        for chunk in iter(lambda:src.read(1024*1024),b''): out.write(chunk);digest.update(chunk);length+=len(chunk)
                    after=path.stat()
                    if (before.st_size,before.st_mtime_ns,before.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino) or length!=before.st_size: raise RuntimeError('Arquivo alterado durante backup: '+rel)
                    records[rel]={'bytes':length,'sha256':digest.hexdigest()}
                    print('BACKUP',rel,flush=True)
            z.writestr('SNAPSHOT_MANIFEST.json',json.dumps({'project':root.name,'timestamp':stamp,'excluded_dirs':sorted(EXCLUDED),'skipped':skipped,'files':records},indent=2,ensure_ascii=False))
        with zipfile.ZipFile(tmp) as z:
            if z.testzip(): raise RuntimeError('CRC inválido')
            for rel,meta in records.items():
                h=hashlib.sha256()
                with z.open('project/'+rel) as f:
                    for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
                if h.hexdigest()!=meta['sha256']: raise RuntimeError('Hash inválido: '+rel)
        os.link(tmp,final) # never overwrite a prior snapshot
        print('BACKUP_OK',final,flush=True);return final
    finally:
        Path(tmp).unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--project',required=True);p.add_argument('--destination',required=True);a=p.parse_args()
    try:snapshot(a.project,a.destination)
    except Exception as e: print('ERROR:',e,file=sys.stderr);return 1
    return 0
if __name__=='__main__':
    import signal
    def _stop(_sig,_frame):raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,_stop)
    sys.exit(main())
