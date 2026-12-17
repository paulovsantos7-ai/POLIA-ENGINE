"""Data-only world defaults. Generated Rust contains only two validated booleans."""
import os,re,tempfile
from pathlib import Path
PATTERN=r'// POLIA WORLD 01\npub const SKY: bool = (true|false);\npub const CLOUDS: bool = (true|false);\n'
TEMPLATES=(('Palmeira','realistic_palm_tree_free.glb'),('Azaleia','rhododendron_-_azalea__free_download.glb'),('Galho musgoso','tree_broken_mossy_branch_pbr_photogrammetry_free.glb'),('Trepadeira','vine_with_branch_3d_model_free.glb'))
def encode(sky,clouds):
    if type(sky) is not bool or type(clouds) is not bool or (clouds and not sky):raise ValueError('Nuvens exigem céu ativo; valores booleanos obrigatórios.')
    return ('// POLIA WORLD 01\npub const SKY: bool = '+str(sky).lower()+';\npub const CLOUDS: bool = '+str(clouds).lower()+';\n').encode()
def decode(data):
    m=re.fullmatch(PATTERN,data.decode('ascii'))
    if not m:raise ValueError('Configuração POLIA WORLD divergente.')
    s,c=(x=='true' for x in m.groups());encode(s,c);return s,c
def atomic(path,data):
    path=Path(path)
    if path.is_symlink():raise ValueError('Symlink recusado: '+str(path))
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.polia-world-')
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.chmod(tmp,0o644);os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def catalog(root,downloads=None):
    d=Path(downloads or Path.home()/'Downloads'); result=[]
    for label,name in TEMPLATES:
        p=d/name
        if p.is_file() and not p.is_symlink() and 12<=p.stat().st_size<=32*1024**2:result.append((label,p))
    folder=Path(root)/'.studio/flora_templates'
    if folder.is_dir() and not folder.is_symlink():
        for p in sorted(folder.glob('*.glb'))[:128]:
            if p.is_file() and not p.is_symlink() and 12<=p.stat().st_size<=32*1024**2:result.append((p.stem,p))
    return result
