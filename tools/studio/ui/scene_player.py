"""Qt job orchestration; owns neither scene data nor GPU resources."""
import json,sys,tempfile,shutil
from pathlib import Path
from PySide6.QtGui import QAction,QKeySequence
from PySide6.QtWidgets import QFileDialog,QToolBar
from core.config import STUDIO

class ScenePlayer:
    def __init__(self,w):
        self.w=w;self.tmp=None
        menu=next((a.menu() for a in w.menuBar().actions() if a.text()=='Cena'),None)
        if menu is None:raise RuntimeError('Menu Cena ausente')
        for key,label,shortcut,fn in [('play_scene','Play Scene','F5',self.play),('export_scene','Exportar cena nativa','',self.export)]:
            a=QAction(label,w)
            if shortcut:a.setShortcut(QKeySequence(shortcut))
            a.triggered.connect(lambda checked=False,f=fn:f());w.actions[key]=a;menu.addAction(a)
            toolbar=next((t for t in w.findChildren(QToolBar) if t.windowTitle()=='Pipeline'),None)
            if toolbar and key=='play_scene':toolbar.insertAction(w.actions['play'],a)
        w.runner.done.connect(self.cleanup);w.set_status('Idle')
    def cleanup(self,*_):
        if self.tmp is not None:shutil.rmtree(self.tmp,ignore_errors=True);self.tmp=None
    def launch(self,extra):
        w=self.w
        try:
            w.composer.guard()
            exe=w.project/'host_renderer/target/release/polia_scene'
            if not exe.is_file():raise ValueError('Runtime não compilado; execute o instalador.')
            parent=w.project/'.studio';parent.mkdir(exist_ok=True)
            self.tmp=Path(tempfile.mkdtemp(prefix='scene_play_',dir=parent))
            source=self.tmp/'scene.polia';source.write_text(json.dumps(w.composer.doc,ensure_ascii=False,allow_nan=False),encoding='utf-8')
            w.job='scene_runtime';w.values=None
            w.runner.start(sys.executable,[str(STUDIO/'core/scene_pack.py'),'--project',str(w.project),'--scene',str(source),'--output',str(self.tmp/'scene.bin'),*extra],str(w.project))
        except Exception as e:self.cleanup();w.job=None;w.err(str(e))
    def play(self):
        if self.w.runner.busy:return
        self.launch(['--play'])
    def export(self):
        if self.w.runner.busy:return
        p=QFileDialog.getExistingDirectory(self.w,'Pasta pai da nova distribuição',str(Path.home()/'Downloads'))
        if not p:return
        from datetime import datetime
        out=Path(p)/('POLIA_SCENE_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
        self.launch(['--export-dir',str(out)])

def install(w):
    w.scene_player=ScenePlayer(w)
