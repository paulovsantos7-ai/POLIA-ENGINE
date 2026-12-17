"""POLIA native Linux release: build-time only, no Python dependency in game."""
import argparse, hashlib, json, os, platform, re, shutil, signal, struct, subprocess, sys, tempfile
from pathlib import Path

ATLAS = 'assets/avis_directional'
PAYLOAD = {
    'host_renderer/target/release/host_renderer': 'host_renderer',
    'build/libsimcore.so': 'build/libsimcore.so',
    **{f'{ATLAS}/{n}': f'{ATLAS}/{n}' for n in ('atlas.png','normal.png','manifest.json')},
}
MAX_FILE = 256 * 1024 * 1024
LAUNCH = '''#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$(readlink -f -- "$0")")"
if [[ "${1:-}" == --verify ]]; then
    exec sha256sum -c SHA256SUMS
fi
if [[ $(uname -s) != Linux || $(uname -m) != x86_64 ]]; then
    echo "POLIA: Linux x86-64 required" >&2; exit 2
fi
unset ARGUS_CASE ARGUS_OUT ARGUS_GPU_OUT CONVERGENCE CONVERGENCE_SMOKE CONVERGENCE_PROFILE_OUT GODEBUG LD_PRELOAD LD_AUDIT
export PRIMA_CAUSA=1
export LD_LIBRARY_PATH="$PWD/build"
exec ./host_renderer "$@"
'''
README = '''POLIA | Native Linux x86-64 | Robin 360

Run: bash Jogar.sh
Verify files: bash Jogar.sh --verify
No compiler, IDE, Studio, Python, Node.js or internet required to play.
Requires compatible Linux glibc, system libraries, graphical session and Vulkan driver.
Built for the build host ABI; compatibility on other distributions is NOT certified.
Do not distribute until rights to every source asset and dependency have been verified.
Declared attribution from original Studio: Eurasian Robin, Nestaeric, Sketchfab, CC BY 4.0.
Bake adapted from the original model. Verify attribution and changes before redistribution.
https://sketchfab.com/3d-models/eurasian-robin-free-download-1fe1c2ba2c854eaca7703cce3c296b57
https://creativecommons.org/licenses/by/4.0/
GAIA materials, if compiled in, are embedded in the renderer; verify their licenses too.
SHA256 checks detect corruption, not malicious replacement of the entire package.
'''

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def safe(root,rel):
    p=root/rel
    if p.resolve()!=p or not p.is_file() or not 0<p.stat().st_size<=MAX_FILE:
        raise ValueError('Missing/unsafe/oversize file: '+rel)
    return p

def atlas(root):
    m=safe(root,f'{ATLAS}/manifest.json')
    if m.stat().st_size>1024*1024: raise ValueError('Manifest too large')
    d=json.loads(m.read_text(encoding='utf-8'))
    expected={'version':1,'views':16,'frames':16,'cell':192,'atlas_width':3072,'atlas_height':3072,'layout':'row=view,column=frame','albedo_space':'srgb','normal_space':'view_xyz','alpha_mismatch':0}
    if not isinstance(d,dict) or any(d.get(k)!=v for k,v in expected.items()):
        raise ValueError('AVIS360 contract mismatch')
    for n in ('atlas.png','normal.png'):
        p=safe(root,f'{ATLAS}/{n}')
        with p.open('rb') as f: header=f.read(33)
        if len(header)!=33 or header[:16]!=b'\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR' or struct.unpack('>II',header[16:24])!=(3072,3072):
            raise ValueError('Invalid PNG header: '+n)
        if d.get(n+'_sha256')!=sha(p): raise ValueError('Atlas hash mismatch: '+n)
    return d

def elf(p,typ):
    with p.open('rb') as f: h=f.read(64)
    if len(h)!=64 or h[:6]!=b'\x7fELF\x02\x01' or struct.unpack_from('<H',h,18)[0]!=62 or struct.unpack_from('<H',h,16)[0] not in typ:
        raise ValueError('Not an expected Linux x86-64 ELF: '+p.name)

def env_for(root=None):
    e=os.environ.copy()
    for k in ('LD_PRELOAD','LD_AUDIT','LD_LIBRARY_PATH','GODEBUG','ARGUS_CASE','ARGUS_OUT','ARGUS_GPU_OUT','CONVERGENCE','CONVERGENCE_SMOKE','CONVERGENCE_PROFILE_OUT'):
        e.pop(k,None)
    e['LC_ALL']='C'
    if root is not None: e['LD_LIBRARY_PATH']=str(root/'build')
    return e

def build(project):
    root=Path(project).resolve(); atlas(root)
    if platform.system()!='Linux' or platform.machine()!='x86_64': raise ValueError('Build requires Linux x86-64')
    e=env_for(); e['PATH']=os.pathsep.join([e.get('PATH',''),str(Path.home()/'.cargo/bin'),'/usr/local/go/bin',str(Path.home()/'go/bin')]); e['CARGO_NET_OFFLINE']='true'; e['GOPROXY']='off'; e['GOTOOLCHAIN']='local'; e['CGO_ENABLED']='1'
    for t in ('go','gcc','cargo','make'):
        if not shutil.which(t,path=e['PATH']): raise ValueError('Missing tool: '+t)
    e.pop('CARGO_TARGET_DIR',None)
    subprocess.run(['go','test','./...'],cwd=root/'simcore',env=e,check=True)
    subprocess.run(['make','build-go'],cwd=root,env=e,check=True)
    subprocess.run(['cargo','build','--release','--locked','--offline','--target-dir',str(root/'host_renderer/target')],cwd=root/'host_renderer',env=e,check=True)
    print('POLIA_BUILD_OK',flush=True)

def dependencies(stage):
    # ldd is used only on trusted local build outputs, never downloaded binaries.
    reports=[]
    for p in (stage/'host_renderer',stage/'build/libsimcore.so'):
        r=subprocess.run(['ldd',str(p)],env=env_for(stage),capture_output=True,text=True,check=True)
        if 'not found' in r.stdout or 'not found' in r.stderr: raise ValueError('Missing system library:\n'+r.stdout+r.stderr)
        if p.name=='host_renderer':
            m=re.search(r'^\s*libsimcore\.so\s*=>\s*(.*?)\s+\(0x[0-9a-fA-F]+\)',r.stdout,re.M)
            if not m or Path(m.group(1)).resolve()!=stage/'build/libsimcore.so': raise ValueError('libsimcore must resolve inside release')
        # retain SONAMEs, not host paths (privacy and relocation).
        reports.append(p.name+'\n'+'\n'.join('  '+line.strip().split()[0].rsplit('/',1)[-1] for line in r.stdout.splitlines() if line.strip()))
    return '\n'.join(reports)+'\n'

def inventory(stage):
    return {p.relative_to(stage).as_posix():sha(p) for p in sorted(stage.rglob('*')) if p.is_file() and p.name!='SHA256SUMS'}

def guard_release(path):
    root=Path(path).resolve()
    if not root.is_dir(): raise ValueError('Release missing')
    allowed=set(PAYLOAD.values())|{'Jogar.sh','LEIA.txt','SYSTEM_LIBS.txt','RELEASE.json','SHA256SUMS'}
    for p in root.rglob('*'):
        if p.is_symlink() or not (p.is_file() or p.is_dir()): raise ValueError('Unsafe release entry: '+str(p))
    files={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    if files!=allowed: raise ValueError('Release allowlist mismatch: '+str(files^allowed))
    expected=''.join(f'{h}  {n}\n' for n,h in inventory(root).items())
    if (root/'SHA256SUMS').read_text()!=expected: raise ValueError('Release integrity mismatch')
    atlas(root); elf(root/'host_renderer',{2,3}); elf(root/'build/libsimcore.so',{3})

def export(project,output):
    root=Path(project).resolve(); out=Path(output).resolve()
    if out.exists() or out==root or out in root.parents: raise ValueError('Output must be new and distinct')
    atlas(root)
    src={a:safe(root,a) for a in PAYLOAD}
    elf(src['host_renderer/target/release/host_renderer'],{2,3}); elf(src['build/libsimcore.so'],{3})
    out.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix='.polia-release-',dir=out.parent))
    try:
        for a,b in PAYLOAD.items():
            dest=stage/b; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(src[a],dest); dest.chmod(0o755 if b in ('host_renderer','build/libsimcore.so') else 0o644)
        atlas(stage)
        (stage/'SYSTEM_LIBS.txt').write_text(dependencies(stage))
        (stage/'Jogar.sh').write_text(LAUNCH); (stage/'Jogar.sh').chmod(0o755)
        (stage/'LEIA.txt').write_text(README)
        meta={'format':'polia-native-release','version':1,'target':'linux-x86_64','mode':'robin360','host_libc':platform.libc_ver(),'files':{b:{'sha256':sha(stage/b),'bytes':(stage/b).stat().st_size} for b in PAYLOAD.values()},'runtime_test':'not_run','source':'current matrix, not unpromoted Studio preview'}
        (stage/'RELEASE.json').write_text(json.dumps(meta,indent=2)+'\n')
        (stage/'SHA256SUMS').write_text(''.join(f'{h}  {n}\n' for n,h in inventory(stage).items()))
        guard_release(stage)
        if out.exists(): raise FileExistsError(out)
        stage.chmod(0o755); stage.rename(out)
        print('RELEASE_OK',out,flush=True)
        print('POLIA_PACKAGE_BYTES',sum(p.stat().st_size for p in out.rglob('*') if p.is_file()),flush=True)
    finally:
        if stage.exists(): shutil.rmtree(stage)

if __name__=='__main__':
    def stop(*_): raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,stop)
    ap=argparse.ArgumentParser(); ap.add_argument('--project',required=True); ap.add_argument('--output'); ap.add_argument('--build',action='store_true'); ap.add_argument('--build-only',action='store_true'); a=ap.parse_args()
    try:
        if a.build_only and (a.output or a.build): raise ValueError('--build-only is exclusive')
        if not a.build_only and not a.output: raise ValueError('--output required')
        if a.build or a.build_only: build(a.project)
        if not a.build_only: export(a.project,a.output)
    except (Exception,KeyboardInterrupt) as e: print('POLIA_EXPORT_FAIL:',e,file=sys.stderr); sys.exit(1)
