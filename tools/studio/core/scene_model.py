"""Data-only scene contract; independent of Qt and runtime."""
import hashlib,json,math,os,tempfile,uuid
from pathlib import Path
from core import polia_project as legacy, scene_behavior as behavior
FORMAT='polia-scene'; VERSION='1.1.0'; LIMIT=128; MAX_ASSETS=32

def empty():
    return {'format':FORMAT,'version':VERSION,'world':{'sky':True,'clouds':False},'assets':{},'instances':[]}

def require(ok,msg):
    if not ok: raise ValueError(msg)

def hash_file(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()

def asset(root,manifest):
    # Existing inspector validates paired atlas, color space, alpha and dimensions.
    p=legacy.resolve(root,legacy.relative(root,manifest))
    raw=legacy.read_json(p)
    if isinstance(raw,list):a=next((r for r in raw if isinstance(r,dict) and r.get('mode')=='albedo'),{})
    elif isinstance(raw,dict):a=raw if raw.get('layout')=='row=view,column=frame' else raw.get('albedo',{})
    else:a={}
    require(isinstance(a,dict) and all(type(a.get(k)) is int and 0<a[k]<=3072 for k in ('atlas_width','atlas_height')),'Atlas maior que 3072² ou inválido')
    _,meta,refs,_=legacy.descriptor(root,p)
    require(meta['cell']<=1024 and meta['frames']<=256 and meta['views']<=16,'Atlas fora do orçamento de autoria')
    a={'refs':refs,'cell':meta['cell'],'kind':meta['kind'],'clip':meta['clip']}
    # Hash of the full descriptor: same manifest text may refer to different pixels.
    key=hashlib.sha256(json.dumps(a,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return key,a

def new_instance(key,label,x=0,y=0,z=0,height=4):
    return dict(id=uuid.uuid4().hex,asset=key,label=label[:120],x=x,y=y,z=z,height=height,behavior=behavior.defaults())

def validate(doc,root,verify=True):
    legacy.keys(doc,'format version world assets instances');require(doc['format']==FORMAT and doc['version'] in ('1.0.0',VERSION),'Versão de cena incompatível')
    w=doc['world'];legacy.keys(w,'sky clouds');require(type(w['sky']) is bool and type(w['clouds']) is bool and (w['sky'] or not w['clouds']),'Atmosfera inválida')
    assets=doc['assets'];inst=doc['instances'];require(type(assets) is dict and len(assets)<=MAX_ASSETS and type(inst) is list and len(inst)<=LIMIT,'Limite de cena excedido')
    for key,a in assets.items():
        legacy.keys(a,'refs cell kind clip');require(type(a['cell']) is int and 1<=a['cell']<=1024 and a['kind'] in ('legacy','directional') and type(a['clip']) is str,'Contrato de atlas inválido')
        require(type(a['refs']) is list and len(a['refs'])==3,'Referências inválidas');roles={}
        for r in a['refs']:
            legacy.keys(r,'role path sha256');role=r['role'];require(role in ('manifest','albedo','normal') and role not in roles,'Role inválido')
            p=legacy.resolve(root,r['path']);roles[role]=p
            if verify:require(hash_file(p)==r['sha256'],'Asset alterado: '+r['path'])
        require(hashlib.sha256(json.dumps(a,sort_keys=True,ensure_ascii=False).encode()).hexdigest()==key,'ID de asset inválido')
        if verify:
            k,actual=asset(root,roles['manifest']);require(k==key and actual==a,'Contrato do atlas divergente')
    ids=set();used=set()
    for i in inst:
        legacy.keys(i,'id asset label x y z height'+(' behavior' if doc['version']==VERSION else ''));behavior.of(i);require(type(i['id']) is str and len(i['id'])==32 and i['id'] not in ids and i['asset'] in assets,'Instância inválida');ids.add(i['id']);used.add(i['asset'])
        require(type(i['label']) is str and 0<len(i['label'])<=120,'Nome inválido')
        for k,lo,hi in [('x',-280,280),('y',-20,150),('z',-270,270),('height',.25,30)]:
            v=i[k];require(type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi,'Transformação inválida: '+k)
    require(used==set(assets),'Assets não utilizados')
    return doc

def save(path,doc,root):
    p=Path(path);require(p.suffix.lower()=='.polia','Extensão .polia obrigatória');validate(doc,root)
    b=(json.dumps(doc,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode();require(len(b)<=legacy.MAX_JSON,'Projeto excede 1 MiB')
    fd,tmp=tempfile.mkstemp(prefix='.polia-scene-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(b);f.flush();os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:Path(tmp).unlink(missing_ok=True)

def load(path,root):
    require(Path(path).suffix.lower()=='.polia','Extensão .polia obrigatória');
    doc=validate(legacy.read_json(path),root)
    if doc['version']=='1.0.0':
        for i in doc['instances']:i['behavior']=behavior.defaults()
        doc['version']=VERSION
    return doc
