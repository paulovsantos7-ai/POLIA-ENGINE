import hashlib, json, os, shutil, struct, subprocess, tempfile, unittest, zlib
from pathlib import Path
try:
    from core import release as r
except ImportError:
    import release as r

class NativeRelease(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='POLIA test '); cls.base=Path(cls.tmp.name); cls.fixture=cls.base/'fixture'; p=cls.fixture
        (p/'build').mkdir(parents=True); (p/'host_renderer/target/release').mkdir(parents=True); a=p/r.ATLAS; a.mkdir(parents=True)
        c=cls.base/'sim.c'; c.write_text('int polia_probe(void){return 42;}\n')
        subprocess.run(['gcc','-shared','-fPIC','-Wl,-soname,libsimcore.so','-o',str(p/'build/libsimcore.so'),str(c)],check=True)
        c.write_text('#include <stdio.h>\n#include <stdlib.h>\nextern int polia_probe(void);\nint main(void){FILE*f=fopen("assets/avis_directional/atlas.png","rb"); if(!f||!getenv("PRIMA_CAUSA")||polia_probe()!=42)return 1; fclose(f); puts("FIXTURE_RUN_OK");return 0;}\n')
        subprocess.run(['gcc','-o',str(p/'host_renderer/target/release/host_renderer'),str(c),'-L'+str(p/'build'),'-lsimcore'],check=True)
        def chunk(k,b): return struct.pack('>I',len(b))+k+b+struct.pack('>I',zlib.crc32(k+b)&0xffffffff)
        png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',3072,3072,8,6,0,0,0))+chunk(b'IDAT',zlib.compress((b'\0'+b'\xff'*12288)*3072,1))+chunk(b'IEND',b'')
        d={'version':1,'views':16,'frames':16,'cell':192,'atlas_width':3072,'atlas_height':3072,'layout':'row=view,column=frame','albedo_space':'srgb','normal_space':'view_xyz','alpha_mismatch':0}
        for n in ('atlas.png','normal.png'): (a/n).write_bytes(png);d[n+'_sha256']=hashlib.sha256(png).hexdigest()
        (a/'manifest.json').write_text(json.dumps(d)); (p/'secret.glb').write_text('excluded')
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def setUp(self):
        self.work=Path(tempfile.mkdtemp(dir=self.base)); self.root=self.work/'source'; shutil.copytree(self.fixture,self.root); self.out=self.work/'release'
    def tearDown(self): shutil.rmtree(self.work)
    def test_relocatable(self):
        r.export(self.root,self.out); r.guard_release(self.out); self.assertFalse((self.out/'secret.glb').exists()); moved=self.work/'Moved game with spaces'; self.out.rename(moved); shutil.rmtree(self.root)
        for args in (['--verify'],[]):
            o=subprocess.run(['bash',str(moved/'Jogar.sh'),*args],cwd=self.base,capture_output=True,text=True,check=True)
        self.assertIn('FIXTURE_RUN_OK',o.stdout)
    def test_missing_directional(self):
        shutil.rmtree(self.root/r.ATLAS); self.assertRaises(ValueError,r.export,self.root,self.out); self.assertFalse(self.out.exists())
    def test_hash(self):
        with (self.root/r.ATLAS/'atlas.png').open('ab') as f:f.write(b'x')
        self.assertRaises(ValueError,r.export,self.root,self.out); self.assertFalse(self.out.exists())
    def test_wrong_manifest(self):
        p=self.root/r.ATLAS/'manifest.json'; d=json.loads(p.read_text());d['views']=1;p.write_text(json.dumps(d));self.assertRaises(ValueError,r.export,self.root,self.out)
    def test_wrong_elf(self):
        (self.root/'build/libsimcore.so').write_bytes(b'mock');self.assertRaises(ValueError,r.export,self.root,self.out)
    def test_symlink(self):
        p=self.root/r.ATLAS/'normal.png';p.unlink();p.symlink_to(self.fixture/r.ATLAS/'normal.png');self.assertRaises(ValueError,r.export,self.root,self.out)
    def test_existing(self):
        self.out.mkdir();(self.out/'keep').write_text('keep');self.assertRaises(ValueError,r.export,self.root,self.out);self.assertEqual((self.out/'keep').read_text(),'keep')
    def test_tamper(self):
        r.export(self.root,self.out);(self.out/'LEIA.txt').write_text('tampered');self.assertRaises(ValueError,r.guard_release,self.out)
    def test_extra(self):
        r.export(self.root,self.out);(self.out/'bad.blend').write_text('bad');self.assertRaises(ValueError,r.guard_release,self.out)
    def test_missing_link(self):
        c=self.work/'no.c';c.write_text('int main(void){return 0;}');subprocess.run(['gcc','-o',str(self.root/'host_renderer/target/release/host_renderer'),str(c)],check=True);self.assertRaises(ValueError,r.export,self.root,self.out);self.assertFalse(self.out.exists())
if __name__=='__main__':unittest.main()
