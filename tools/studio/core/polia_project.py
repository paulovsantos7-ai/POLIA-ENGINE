"""Versioned, data-only project descriptor. No commands, URLs or auto-execution."""
import hashlib
import json
import math
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from PIL import Image, ImageChops
from core.atlas_inspector import inspect, sha

FORMAT = 'polia-project'
VERSION = '1.0.0'
MAX_JSON = 1024 * 1024
MAX_ASSET = 256 * 1024 * 1024

def require(ok, message):
    if not ok:
        raise ValueError(message)

def keys(obj, expected):
    require(type(obj) is dict and set(obj) == set(expected.split()), 'Campos inválidos ou não suportados')

def unique(pairs):
    result = {}
    for k, v in pairs:
        require(k not in result, 'Chave JSON duplicada: ' + k)
        result[k] = v
    return result

def read_json(path):
    with Path(path).open('rb') as f:
        data = f.read(MAX_JSON + 1)
    require(len(data) <= MAX_JSON, 'JSON maior que 1 MiB')
    return json.loads(data.decode('utf-8'), object_pairs_hook=unique,
                      parse_constant=lambda x: require(False, 'Número inválido: ' + x))

def resolve(root, rel):
    require(type(rel) is str and 0 < len(rel) <= 4096 and '\\' not in rel and ':' not in rel and '\x00' not in rel, 'Referência inválida')
    p = PurePosixPath(rel)
    require(not p.is_absolute() and all(x not in ('', '.', '..') for x in rel.split('/')), 'Caminho não relativo ou travessia de diretório')
    root = Path(root).resolve(strict=True)
    file = (root / p).resolve(strict=True)
    require(file.is_relative_to(root) and file.is_file(), 'Asset fora da matriz ou ausente: ' + rel)
    require(file.stat().st_size <= MAX_ASSET, 'Asset maior que 256 MiB: ' + rel)
    return file

def relative(root, path):
    return Path(path).resolve(strict=True).relative_to(Path(root).resolve(strict=True)).as_posix()

def descriptor(root, manifest):
    root = Path(root).resolve(strict=True)
    path = resolve(root, relative(root, manifest))
    require(path.suffix.lower() == '.json', 'Manifesto deve ser JSON')
    raw = read_json(path)
    if isinstance(raw, dict) and raw.get('layout') == 'row=view,column=frame':
        a = raw
        require(type(a.get('version')) is int and a['version'] == 1 and a.get('albedo_space') == 'srgb' and a.get('normal_space') == 'view_xyz', 'Contrato direcional incompatível')
        require(all(type(a.get(k)) is int for k in ('views','frames','cell','atlas_width','atlas_height')), 'Dimensões direcionais inválidas')
        views, frames, cell = a['views'], a['frames'], a['cell']
        require((views, frames, cell, a['atlas_width'], a['atlas_height']) == (16,16,192,3072,3072), 'AVIS 360 exige 16×16 / 192 px / 3072²')
        cols, rows = frames, views
        paths = {k:resolve(root, relative(root,path.parent / n)) for k,n in [('albedo','atlas.png'),('normal','normal.png')]}
        alpha = []
        for role, p in paths.items():
            require(p.parent == path.parent, 'PNG fora da pasta do manifesto')
            require(sha(p) == a.get(p.name+'_sha256'), 'Hash interno do atlas direcional divergente: '+p.name)
            with Image.open(p) as im:
                require(im.format == 'PNG' and im.mode == 'RGBA' and im.size == (3072,3072), 'PNG direcional inválido')
                alpha.append(im.getchannel('A'))
        require(ImageChops.difference(*alpha).getbbox() is None, 'Alfa direcional divergente')
        for y in range(rows):
            for x in range(cols):
                require(alpha[0].crop((x*cell,y*cell,(x+1)*cell,(y+1)*cell)).getbbox() is not None, 'Célula direcional vazia')
        kind = 'directional'
    else:
        # Preflight confinement before the existing inspector opens PNGs.
        records = {r['mode']:r for r in raw} if isinstance(raw,list) else raw
        for role, name in [('albedo','atlas.png'),('normal','normal.png')]:
            p = resolve(root,relative(root,path.parent / records[role].get('file',name)))
            require(p.parent == path.parent, 'PNG fora da pasta do manifesto')
        info = inspect(path)
        a = info['records']['albedo']
        frames, cols, rows, cell, views = a['frames'],a['cols'],a['rows'],a['cell'],1
        paths = {k:Path(v) for k,v in info['paths'].items()}
        kind = 'legacy'
    duration = a.get('duration')
    require(type(duration) in (int,float) and math.isfinite(duration) and 0.01 <= duration <= 3600, 'Duração inválida')
    require(type(a.get('clip')) is str and 0<len(a['clip'])<=1024, 'Clip inválido')
    scene = dict(kind=kind,clip=a['clip'],views=views,frames=frames,cols=cols,rows=rows,cell=cell,durationSeconds=duration)
    settings = dict(width=cell,height=cell,fps=frames/duration,durationFrames=frames,autoplay=False)
    assets = [dict(role=k,path=relative(root,p),sha256=sha(p)) for k,p in [('manifest',path),*paths.items()]]
    return settings,scene,assets,paths

def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

def create(root, manifest, name, view=0, mode='albedo', created=None):
    settings,scene,assets,_ = descriptor(root,manifest)
    scene.update(view=view,previewMode=mode)
    stamp=now()
    doc=dict(format=FORMAT,version=VERSION,metadata=dict(name=name,createdAt=created or stamp,modifiedAt=stamp),settings=settings,
             sequence=dict(layers=[],elements=[],keyframes=[],curves=[],scene=scene),assets=assets)
    validate(doc,root)
    return doc

def validate(doc,root):
    keys(doc,'format version metadata settings sequence assets')
    require(doc['format']==FORMAT and doc['version']==VERSION, 'Formato ou versão incompatível')
    md=doc['metadata'];keys(md,'name createdAt modifiedAt')
    require(type(md['name']) is str and 0<len(md['name'].strip())<=160,'Nome inválido')
    for k in ('createdAt','modifiedAt'):
        require(type(md[k]) is str and len(md[k])<=64,'Data inválida')
        require(datetime.fromisoformat(md[k]).tzinfo is not None,'Data sem fuso')
    require(datetime.fromisoformat(md['createdAt'])<=datetime.fromisoformat(md['modifiedAt']),'Datas fora de ordem')
    s=doc['settings'];keys(s,'width height fps durationFrames autoplay')
    require(s['autoplay'] is False and all(type(s[k]) is int for k in ('width','height','durationFrames')) and type(s['fps']) in (int,float),'Settings inválidos')
    q=doc['sequence'];keys(q,'layers elements keyframes curves scene')
    require(all(type(q[k]) is list and not q[k] for k in ('layers','elements','keyframes','curves')),'Editor multicamada ainda não suportado')
    scene=q['scene'];keys(scene,'kind clip views frames cols rows cell durationSeconds view previewMode')
    require(type(scene['view']) is int and type(scene['views']) is int and 0<=scene['view']<scene['views'] and scene['previewMode'] in ('albedo','normal'),'Vista ou modo inválido')
    require(all(type(scene[k]) is int for k in ('frames','cols','rows','cell')) and type(scene['durationSeconds']) in (float,int),'Contrato de sequência inválido')
    require(type(doc['assets']) is list and len(doc['assets'])==3,'Esperados manifesto, albedo e normal')
    found={}
    for asset in doc['assets']:
        keys(asset,'role path sha256');role=asset['role']
        require(type(role) is str and role in ('manifest','albedo','normal') and role not in found,'Role inválido ou duplicado')
        p=resolve(root,asset['path']);require(type(asset['sha256']) is str and re.fullmatch('[0-9a-f]{64}',asset['sha256']) and sha(p)==asset['sha256'],'Asset alterado: '+asset['path']);found[role]=p
    expected,meta,refs,_=descriptor(root,found['manifest'])
    require(s==expected and all(scene[k]==v for k,v in meta.items()),'Settings/sequence não correspondem ao manifesto')
    require({a['role']:a for a in refs}=={a['role']:a for a in doc['assets']},'Referências não correspondem ao par de atlas')
    return found['manifest']

def load(path,root):
    require(Path(path).suffix.lower()=='.polia','Extensão obrigatória: .polia')
    doc=read_json(path);manifest=validate(doc,root);return doc,manifest

def save(path,doc,root):
    path=Path(path)
    require(path.suffix.lower()=='.polia','Extensão obrigatória: .polia')
    validate(doc,root)
    data=(json.dumps(doc,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8')
    require(len(data)<=MAX_JSON,'Projeto maior que 1 MiB')
    fd,tmp=tempfile.mkstemp(prefix='.polia-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
