"""Project persistence controller; never launches jobs or promotes assets."""
from pathlib import Path
from PySide6.QtCore import QObject
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QFileDialog
from core import polia_project as polia

class PoliaController(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.w=window; self.path=None; self.created=None; self.root=None
        menu=window.menuBar().actions()[0].menu()
        for key,label,shortcut,fn in [('polia_open','Carregar projeto .polia','Ctrl+O',self.open),('polia_save','Salvar projeto .polia','Ctrl+S',self.save),('polia_as','Salvar projeto como…','Ctrl+Shift+S',lambda:self.save(True))]:
            act=QAction(label,window);act.setShortcut(QKeySequence(shortcut));act.triggered.connect(lambda checked=False,f=fn:f());menu.addAction(act);window.actions[key]=act
        window.set_status('Idle')
    def guard(self):
        if self.w.runner.busy:raise ValueError('Encerre o job atual antes de salvar/carregar.')
        if not self.w.project:raise ValueError('Abra a pasta da matriz POLIGLOTA primeiro.')
    def save(self,as_new=False):
        w=self.w
        try:
            self.guard()
            if hasattr(w,'composer') and w.workspace.currentWidget() is w.composer:
                return w.composer.save(as_new)
            if not w.preview.path:raise ValueError('Abra um atlas válido antes de salvar.')
            same=self.root==w.project
            path=self.path if same and not as_new else None
            if path is None:
                selected,_=QFileDialog.getSaveFileName(w,'Salvar projeto POLIA',str(w.project/'Robin.polia'),'Projeto POLIA (*.polia)')
                if not selected:return
                path=Path(selected)
                if path.suffix.lower()!='.polia':path=Path(str(path)+'.polia')
            doc=polia.create(w.project,w.preview.path,path.stem,w.preview.view.value(),w.preview.mode.currentText(),self.created if same and path==self.path else None)
            polia.save(path,doc,w.project)
            self.path=path;self.root=w.project;self.created=doc['metadata']['createdAt'];w.log('system','POLIA_SAVE_OK '+str(path))
        except Exception as e:w.err(str(e))
    def open(self,path=None):
        w=self.w
        try:
            self.guard()
            if path is None:
                selected,_=QFileDialog.getOpenFileName(w,'Carregar projeto POLIA',str(w.project),'Projeto POLIA (*.polia)')
                if not selected:return
                path=Path(selected)
            # POLIA_SCENE_DISPATCH: legacy and scene use separate schemas.
            if hasattr(w,'composer') and polia.read_json(path).get('format')=='polia-scene':
                return w.composer.open(path)
            doc,manifest=polia.load(path,w.project)
            # load preflights all PNGs before replacing the preview state.
            s=doc['sequence']['scene'];w.preview.load(manifest,view=s['view'],mode=s['previewMode']);w.workspace.setCurrentWidget(w.preview);w.validation=None
            self.path=Path(path);self.root=w.project;self.created=doc['metadata']['createdAt'];w.log('system','POLIA_LOAD_OK FRAME=0 PAUSED '+str(path))
        except Exception as e:w.err(str(e))
    def reset(self):
        self.path=self.created=self.root=None
