"""Lazy discovery of cooked assets; no atlas is decoded on startup."""
from pathlib import Path
from core import polia_project as legacy

def discover(root):
    root=Path(root); result=[]
    robin=root/'assets/avis_directional/manifest.json'
    if not robin.is_file():robin=root/'assets/avis/manifest.json'
    if robin.is_file():result.append(('Robin • AVIS',robin))
    folder=root/'.studio/candidates'
    if folder.is_dir():
        paths=sorted(folder.glob('cook_*/manifest.json'),key=lambda p:p.parent.name,reverse=True)[:128]
        for p in paths:
            try:
                raw=legacy.read_json(legacy.resolve(root,legacy.relative(root,p)))
                a=next(r for r in raw if r.get('mode')=='albedo') if isinstance(raw,list) else raw['albedo']
                if a.get('clip')=='__static__' and a.get('frames')==1:result.append((str(a.get('source','Objeto'))+' • '+p.parent.name,p))
            except (ValueError,KeyError,TypeError,StopIteration,OSError,AttributeError):continue
    return result
