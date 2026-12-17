import copy, hashlib, json, tempfile, unittest
from pathlib import Path
from PIL import Image
from core import polia_project as p

class PoliaTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.folder=self.root/'assets/avis';self.folder.mkdir(parents=True)
        self.m=self.folder/'manifest.json';self.out=self.root/'demo.polia';self.fixture()
    def tearDown(self):self.tmp.cleanup()
    def fixture(self,directional=False):
        cell,cols,rows,frames=(192,16,16,16) if directional else (64,2,2,3)
        for role,name in [('albedo','atlas.png'),('normal','normal.png')]:
            im=Image.new('RGBA',(cols*cell,rows*cell));c=(120,50,20,255) if role=='albedo' else (128,128,255,255)
            for i in range(cols*rows if directional else frames):
                x,y=i%cols*cell,i//cols*cell;im.paste(c,(x+2,y+2,x+cell-2,y+cell-2))
            im.save(self.folder/name)
        if directional:
            raw=dict(layout='row=view,column=frame',version=1,views=16,frames=16,cell=192,atlas_width=3072,atlas_height=3072,albedo_space='srgb',normal_space='view_xyz',duration=1,clip='Bird')
            for n in ('atlas.png','normal.png'):raw[n+'_sha256']=p.sha(self.folder/n)
        else:
            raw=[dict(source='bird.glb',clip='Bird',frames=frames,cols=cols,rows=rows,cell=cell,atlas_width=cell*cols,atlas_height=cell*rows,duration=1,version=2,mode=role,color_space='srgb' if role=='albedo' else 'linear',normal_space=None if role=='albedo' else 'view_xyz') for role in ('albedo','normal')]
        self.m.write_text(json.dumps(raw))
    def doc(self):return p.create(self.root,self.m,'Voo do Robin')
    def test_roundtrip(self):
        d=self.doc();p.save(self.out,d,self.root);loaded,m=p.load(self.out,self.root);self.assertEqual(d,loaded);self.assertEqual(m,self.m);self.assertFalse(d['settings']['autoplay'])
    def test_directional(self):
        self.fixture(True);d=p.create(self.root,self.m,'360',15,'normal');p.save(self.out,d,self.root);loaded,_=p.load(self.out,self.root);self.assertEqual(loaded['sequence']['scene']['view'],15)
    def test_unknown_version(self):
        d=self.doc();d['version']='2.0.0';self.assertRaises(ValueError,p.validate,d,self.root)
    def test_traversal(self):
        d=self.doc();d['assets'][0]['path']='../manifest.json';self.assertRaises(ValueError,p.validate,d,self.root)
    def test_symlink_escape(self):
        with tempfile.TemporaryDirectory() as outside:
            target=Path(outside)/'outside.json';target.write_text('{}');(self.root/'link.json').symlink_to(target);self.assertRaises(ValueError,p.resolve,self.root,'link.json')
    def test_corrupt(self):
        self.out.write_text('{');self.assertRaises(ValueError,p.load,self.out,self.root)
    def test_hash(self):
        d=self.doc();(self.folder/'atlas.png').write_bytes(b'changed');self.assertRaises(ValueError,p.validate,d,self.root)
    def test_no_commands(self):
        d=self.doc();d['command']='anything';self.assertRaises(ValueError,p.validate,d,self.root)
    def test_invalid_save_preserves_original(self):
        d=self.doc();p.save(self.out,d,self.root);before=self.out.read_bytes();d['settings']['autoplay']=True;self.assertRaises(ValueError,p.save,self.out,d,self.root);self.assertEqual(before,self.out.read_bytes())
    def test_duplicate_keys(self):
        self.out.write_text('{"format":"a","format":"b"}');self.assertRaises(ValueError,p.load,self.out,self.root)
    def test_view_out_of_range(self):
        d=self.doc();d['sequence']['scene']['view']=1;self.assertRaises(ValueError,p.validate,d,self.root)
    def test_unsupported_layers(self):
        d=self.doc();d['sequence']['layers']=[{}];self.assertRaises(ValueError,p.validate,d,self.root)
    def test_large_json(self):
        self.out.write_bytes(b' '* (p.MAX_JSON+1));self.assertRaises(ValueError,p.load,self.out,self.root)
    def test_directional_internal_hash(self):
        self.fixture(True);d=json.loads(self.m.read_text());d['atlas.png_sha256']='0'*64;self.m.write_text(json.dumps(d));self.assertRaises(ValueError,self.doc)
