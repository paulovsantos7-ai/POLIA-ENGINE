#!/usr/bin/env python3
"""Local one-shot directional baker; only publishes after validating both PNGs."""
import hashlib, json, secrets, shutil, tempfile, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, unquote
from PIL import Image, ImageChops
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
VENDOR=ROOT/'tools/studio/vendor/node_modules/three'
MODEL=ROOT/'CHRONOS_ROBIN/robin.glb'
DEST=ROOT/'assets/avis_directional'
TOKEN=secrets.token_urlsafe(24)
LIMIT=48*1024*1024
if not (VENDOR/'build/three.module.js').is_file() or not MODEL.is_file():
    raise SystemExit('Falta Three.js r170 do Studio ou CHRONOS_ROBIN/robin.glb')
if DEST.exists(): raise SystemExit(f'Atlas existente: {DEST}. Para refazer, renomeie a pasta antes.')
DEST.parent.mkdir(parents=True,exist_ok=True)
TMP=Path(tempfile.mkdtemp(prefix='.avis360-',dir=DEST.parent))
LOCK=threading.Lock()
DONE=False

def validate(folder):
    with Image.open(folder/'atlas.png') as a, Image.open(folder/'normal.png') as n:
        for im in (a,n):
            if im.format!='PNG' or im.mode!='RGBA' or im.size!=(3072,3072): raise ValueError('PNG RGBA 3072x3072 obrigatório')
        al=a.getchannel('A'); nl=n.getchannel('A')
        if ImageChops.difference(al,nl).getbbox(): raise ValueError('Cobertura alfa divergente')
        for row in range(16):
            for col in range(16):
                cell=al.crop((col*192,row*192,(col+1)*192,(row+1)*192))
                bounds=cell.getbbox()
                if not bounds: raise ValueError(f'Célula vazia {row}:{col}')
                if bounds[0]==0 or bounds[1]==0 or bounds[2]==192 or bounds[3]==192: raise ValueError(f'Célula cortada {row}:{col}')

class Handler(BaseHTTPRequestHandler):
    def path_key(self):
        p=unquote(urlsplit(self.path).path); prefix=f'/{TOKEN}/'
        if not p.startswith(prefix): raise ValueError('Token inválido')
        return p[len(prefix):]
    def send_json(self,status,obj):
        data=json.dumps(obj).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def do_GET(self):
        try:
            key=self.path_key()
            if key in ('index360.html','bake360.mjs'): p=HERE/key
            elif key=='model.glb': p=MODEL
            elif key.startswith('three/'):
                p=(VENDOR/key[6:]).resolve()
                if not p.is_relative_to(VENDOR.resolve()): raise ValueError('Caminho inválido')
            else: raise ValueError('Arquivo inválido')
            if not p.is_file(): raise ValueError('Arquivo ausente')
            mime='text/html; charset=utf-8' if p.suffix=='.html' else 'text/javascript' if p.suffix in ('.mjs','.js') else 'model/gltf-binary' if p.suffix=='.glb' else 'application/octet-stream'
            self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(p.stat().st_size));self.end_headers()
            with p.open('rb') as f: shutil.copyfileobj(f,self.wfile)
        except (ValueError,OSError): self.send_error(404)
    def do_POST(self):
        global DONE
        try:
            key=self.path_key();length=int(self.headers.get('Content-Length','-1'))
            if key not in ('atlas.png','normal.png','commit') or not 0<=length<=(4096 if key=='commit' else LIMIT): raise ValueError('Upload inválido')
            if self.headers.get('Origin')!=f'http://127.0.0.1:{self.server.server_port}': raise ValueError('Origem inválida')
            data=self.rfile.read(length)
            if len(data)!=length: raise ValueError('Upload incompleto')
            with LOCK:
                if DONE: raise ValueError('Bake encerrado')
                if key!='commit':
                    (TMP/key).write_bytes(data);self.send_json(200,{'ok':True});return
                meta=json.loads(data)
                for k,v in {'clip':'Bird|air_fly_A0','views':16,'frames':16,'cell':192,'elevation':17,'alpha_mismatch':0,'front':'+Z','layout':'row=view,column=frame'}.items():
                    if meta.get(k)!=v: raise ValueError('Manifesto incompatível: '+k)
                if abs(meta['duration']-1)>0.001: raise ValueError('Duração inválida')
                validate(TMP)
                meta.update(version=1,atlas_width=3072,atlas_height=3072,albedo_space='srgb',normal_space='view_xyz',source_sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),three_revision=170)
                for k in ('atlas.png','normal.png'): meta[k+'_sha256']=hashlib.sha256((TMP/k).read_bytes()).hexdigest()
                (TMP/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
                if DEST.exists(): raise ValueError('Destino já existe')
                TMP.rename(DEST);DONE=True
                self.send_json(200,{'path':str(DEST)});print('AVIS_DIRECTIONAL_OK',DEST,flush=True)
                threading.Thread(target=self.server.shutdown,daemon=True).start()
        except Exception as e: self.send_json(400,{'error':str(e)})

try:
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        url=f'http://127.0.0.1:{server.server_port}/{TOKEN}/index360.html'
        print('Abra no Firefox/Chromium:',url,flush=True)
        webbrowser.open(url);server.serve_forever()
except KeyboardInterrupt: pass
finally:
    if TMP.exists(): shutil.rmtree(TMP)
if not DONE: raise SystemExit(1)
