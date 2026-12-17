"""Offline compiler: validated .polia scene -> bounded, path-free native packet."""
import argparse, os, struct, sys, tempfile, shutil, subprocess, hashlib
from pathlib import Path
from PIL import Image
if __package__ in (None, ""):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import scene_model as model, polia_project as legacy, scene_behavior as behavior

MAGIC=b'POLIASC1'; HEADER=struct.Struct('<8sIIII'); ASSET=struct.Struct('<IIIIIIf'); INSTANCE=struct.Struct('<Iffffff')
MAX_TEXELS=32*1024*1024; MAX_PACKET=MAX_TEXELS+8192; MAX_FRAMES=32

def cook(root,doc,output):
    root=Path(root).resolve(strict=True); model.validate(doc,root)
    output=Path(output); output.parent.mkdir(parents=True,exist_ok=True)
    ids=sorted(doc['assets']); indices={k:i for i,k in enumerate(ids)}
    fd,tmp=tempfile.mkstemp(prefix='.scene-',dir=output.parent); total=0
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(HEADER.pack(MAGIC,2,int(doc['world']['sky'])|int(doc['world']['clouds'])*2,len(ids),len(doc['instances'])))
            for key in ids:
                a=doc['assets'][key]; refs={r['role']:r for r in a['refs']}
                p=legacy.resolve(root,refs['manifest']['path']); _,meta,_,paths=legacy.descriptor(root,p)
                # Directional atlas: deliberately choose row zero only for this first runtime.
                count=min(meta['frames'],MAX_FRAMES); cell=meta['cell']; cols=meta['cols']; cap=256 if count==1 else 128
                box=None
                with Image.open(paths['albedo']) as src:
                    for i in range(count):
                        j=i*meta['frames']//count; x=j%cols*cell; y=j//cols*cell
                        frame=src.crop((x,y,x+cell,y+cell)); b=frame.getchannel('A').getbbox()
                        if not b:raise ValueError('Frame vazio')
                        box=b if box is None else (min(box[0],b[0]),min(box[1],b[1]),max(box[2],b[2]),max(box[3],b[3]))
                    bw,bh=box[2]-box[0],box[3]-box[1]; scale=min(1,cap/max(bw,bh)); cw=max(1,round(bw*scale)); ch=max(1,round(bh*scale))
                    nc=min(8,count); nr=(count+nc-1)//nc; w,h=cw*nc,ch*nr; total+=w*h*4
                    if total>MAX_TEXELS:raise ValueError('Orçamento de texels excede 32 MiB')
                    sheet=Image.new('RGBA',(w,h))
                    for i in range(count):
                        j=i*meta['frames']//count; x=j%cols*cell; y=j//cols*cell
                        # One source frame at a time; don't retain a list of decoded frames.
                        frame=src.crop((x+box[0],y+box[1],x+box[2],y+box[3]))
                        sheet.paste(frame.resize((cw,ch),Image.Resampling.LANCZOS),(i%nc*cw,i//nc*ch))
                f.write(ASSET.pack(w,h,nc,count,cw,ch,float(meta['durationSeconds'])));f.write(sheet.tobytes())
                # Verify input did not change during cooking.
                for r in a['refs']:
                    if model.hash_file(legacy.resolve(root,r['path']))!=r['sha256']:raise ValueError('Asset alterado durante cook')
            for i in doc['instances']:f.write(INSTANCE.pack(indices[i['asset']],i['x'],i['y'],i['z'],i['height'],*behavior.native(i)))
            f.flush();os.fsync(f.fileno())
        if Path(tmp).stat().st_size>MAX_PACKET:raise ValueError('Pacote excede limite')
        os.replace(tmp,output)
    finally:Path(tmp).unlink(missing_ok=True)
    print(f'POLIA_SCENE_COOK_OK assets={len(ids)} instances={len(doc["instances"])} texel_bytes={total}',flush=True)
    return output

def environment(root):
    env=os.environ.copy()
    for k in ('LD_PRELOAD','LD_AUDIT','LD_LIBRARY_PATH'):env.pop(k,None)
    env['LD_LIBRARY_PATH']=str(root/'build');env['LC_ALL']='C'
    return env

def export(root,packet,out):
    root=Path(root);out=Path(out).absolute();exe=root/'host_renderer/target/release/polia_scene'
    if out.exists() or out.is_symlink():raise ValueError('Destino já existe')
    if not out.parent.is_dir():raise ValueError('Pasta pai ausente')
    if not exe.is_file():raise ValueError('Runtime ausente')
    env=environment(root);subprocess.run([str(exe),str(packet),'--check'],check=True,env=env)
    stage=Path(tempfile.mkdtemp(prefix='.polia-release-',dir=out.parent))
    try:
        shutil.copy2(exe,stage/'polia_scene');shutil.copy2(packet,stage/'scene.bin')
        deps=subprocess.run(['ldd',str(exe)],env=env,check=True,text=True,capture_output=True).stdout
        if 'not found' in deps:raise ValueError('Biblioteca ausente: '+deps)
        if 'libsimcore.so' in deps:shutil.copy2(root/'build/libsimcore.so',stage/'libsimcore.so')
        # Test relocated binary with only release-local library path.
        env['LD_LIBRARY_PATH']=str(stage);deps=subprocess.run(['ldd',str(stage/'polia_scene')],env=env,check=True,text=True,capture_output=True).stdout
        if 'not found' in deps or str(root) in deps:raise ValueError('Dependência da matriz: '+deps)
        subprocess.run([str(stage/'polia_scene'),str(stage/'scene.bin'),'--check'],check=True,env=env,cwd=stage)
        launch=stage/'Jogar.sh';launch.write_text("""#!/bin/bash
set -euo pipefail
cd -- \"$(dirname -- \"$(readlink -f -- \"$0\")\")\"
if [[ \"${1:-}\" == --verify ]]; then exec sha256sum -c SHA256SUMS; fi
unset LD_PRELOAD LD_AUDIT
export LD_LIBRARY_PATH=\"$PWD\"
exec ./polia_scene scene.bin \"$@\"
""",encoding='utf-8');launch.chmod(0o755)
        (stage/'LEIA.txt').write_text('Linux x86-64, GPU/driver e bibliotecas de sistema compatíveis.\nUso: ./Jogar.sh; verificação: ./Jogar.sh --verify.\nValide as licenças de todos os assets antes de redistribuir.\nCena 2.5D sem física.\n',encoding='utf-8')
        (stage/'SYSTEM_LIBS.txt').write_text(deps,encoding='utf-8')
        (stage/'SHA256SUMS').write_text(''.join(f'{model.hash_file(f)}  {f.name}\n' for f in sorted(stage.iterdir())),encoding='utf-8')
        if out.exists():raise ValueError('Destino criado durante exportação')
        stage.rename(out)
    finally:shutil.rmtree(stage,ignore_errors=True)
    print('POLIA_SCENE_EXPORT_OK '+str(out),flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--project',type=Path,required=True);p.add_argument('--scene',type=Path,required=True);p.add_argument('--output',type=Path,required=True);g=p.add_mutually_exclusive_group();g.add_argument('--play',action='store_true');g.add_argument('--export-dir',type=Path);a=p.parse_args()
    try:
        root=a.project.resolve(strict=True);doc=model.load(a.scene,root);packet=cook(root,doc,a.output)
        if a.play:
            exe=root/'host_renderer/target/release/polia_scene'
            if not exe.is_file():raise ValueError('Runtime ausente: execute instalador')
            env=environment(root)
            os.execve(exe,[str(exe),str(packet)],env)
        if a.export_dir:export(root,packet,a.export_dir)
    except Exception as e:print('POLIA_SCENE_FAIL:',e,file=sys.stderr);return 1
    return 0
if __name__=='__main__':
    raise SystemExit(main())
