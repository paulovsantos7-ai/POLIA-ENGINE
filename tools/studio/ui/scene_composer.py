"""Qt scene authoring. No runtime execution or baking inside this component."""
from pathlib import Path
from PySide6.QtCore import Qt,QSignalBlocker
from PySide6.QtGui import QPixmap,QColor,QPen
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QListWidget,QListWidgetItem,QGraphicsScene,QGraphicsView,QSplitter,QFormLayout,QDoubleSpinBox,QFileDialog,QMessageBox,QCheckBox)
from core import scene_model as m,scene_catalog as catalog,polia_project as legacy
from PIL import Image
from ui.scene_drag import SceneView
from ui import behavior_dialog
from PySide6.QtWidgets import QGraphicsItem

class Composer(QWidget):
    def __init__(self,w):
        super().__init__(w);self.w=w;self.doc=m.empty();self.path=None;self.dirty=False;self.cache={};self.paths=[]
        layout=QVBoxLayout(self);bar=QHBoxLayout();layout.addLayout(bar)
        for name,fn in [('Novo',self.new),('Abrir .polia',lambda:self.w.polia.open()),('Salvar',self.save),('Importar GLB',self.import_glb),('Atualizar biblioteca',self.refresh),('Enquadrar',self.render)]:
            b=QPushButton(name);b.clicked.connect(lambda checked=False,f=fn:self.safe(f));bar.addWidget(b)
        self.info=QLabel('Cena vazia • autoria 2.5D');bar.addWidget(self.info,1)
        split=QSplitter();layout.addWidget(split,1);left=QWidget();l=QVBoxLayout(left);l.addWidget(QLabel('BIBLIOTECA • assets cozidos'));self.library=QListWidget();l.addWidget(self.library,1);self.library.itemDoubleClicked.connect(lambda *_:self.safe(self.add));b=QPushButton('+ Inserir na cena');b.clicked.connect(lambda:self.safe(self.add));l.addWidget(b);l.addWidget(QLabel('INSTÂNCIAS'));self.instances=QListWidget();l.addWidget(self.instances,1);self.instances.currentRowChanged.connect(self.select);b=QPushButton('Remover instância');b.clicked.connect(lambda:self.safe(self.remove));l.addWidget(b);split.addWidget(left)
        self.graphics=QGraphicsScene(self);self.graphics.setBackgroundBrush(QColor('#121b20'));self.view=SceneView(self.graphics,self);self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);split.addWidget(self.view)
        right=QWidget();f=QFormLayout(right);f.addRow(QLabel('INSPECTOR • metros'));self.fields={}
        for k,label,lo,hi in [('x','X',-280,280),('y','Y (altitude)',-20,150),('z','Z (profundidade)',-270,270),('height','Altura',.25,30)]:
            v=QDoubleSpinBox();v.setRange(lo,hi);v.setDecimals(2);v.setSingleStep(.5);v.valueChanged.connect(self.change);self.fields[k]=v;f.addRow(label,v)
        self.behavior_button=QPushButton('ANIMA • Comportamento');self.behavior_button.clicked.connect(lambda:self.safe(self.edit_behavior));f.addRow(self.behavior_button);self.sky=QCheckBox('Céu');self.clouds=QCheckBox('Nuvens');self.sky.setChecked(True);self.sky.toggled.connect(self.world_change);self.clouds.toggled.connect(self.world_change);f.addRow(self.sky);f.addRow(self.clouds);note=QLabel('Arraste: X/Z • Shift: X/Y\nCtrl: grade de 0,5 m\nScroll: zoom • Esc: cancelar\nF5: testar cena nativa.');note.setWordWrap(True);f.addRow(note);split.addWidget(right);split.setSizes([250,800,210]);split.setStretchFactor(1,1)
        self.refresh();self.rebuild()
    def safe(self,fn):
        try:return fn()
        except Exception as e:self.w.err(str(e))
    def guard(self):
        if self.w.runner.busy or not self.w.project:raise ValueError('Encerre o job e abra uma matriz.')
    def confirm(self):
        return not self.dirty or QMessageBox.question(self,'Cena não salva','Descartar as alterações da cena?')==QMessageBox.StandardButton.Yes
    def reset(self):
        self.doc=m.empty();self.path=None;self.dirty=False;self.cache.clear();self.sync_world();self.refresh();self.rebuild()
    def new(self):
        self.guard()
        if self.confirm():self.reset();self.w.workspace.setCurrentWidget(self)
    def refresh(self):
        self.paths=catalog.discover(self.w.project) if self.w.project else [];self.library.clear()
        for label,p in self.paths:self.library.addItem(label)
        if self.paths:self.library.setCurrentRow(0)
    def sync_world(self):
        with QSignalBlocker(self.sky),QSignalBlocker(self.clouds):
            self.sky.setChecked(self.doc['world']['sky']);self.clouds.setChecked(self.doc['world']['clouds']);self.clouds.setEnabled(self.sky.isChecked())
    def world_change(self,*_):
        if not self.sky.isChecked():
            with QSignalBlocker(self.clouds):self.clouds.setChecked(False)
        self.clouds.setEnabled(self.sky.isChecked());self.doc['world']={'sky':self.sky.isChecked(),'clouds':self.clouds.isChecked()};self.dirty=True;self.render()
    def pixmap(self,key,a):
        if key not in self.cache:
            from io import BytesIO
            p=legacy.resolve(self.w.project,next(r['path'] for r in a['refs'] if r['role']=='albedo'));c=a['cell']
            with Image.open(p) as im:
                tile=im.crop((0,0,c,c)).convert('RGBA');bb=tile.getchannel('A').getbbox()
                if not bb:raise ValueError('Primeiro frame vazio')
                tile=tile.crop(bb);buf=BytesIO();tile.save(buf,format='PNG')
            pix=QPixmap();
            if not pix.loadFromData(buf.getvalue(),'PNG'):raise ValueError('Falha ao carregar sprite')
            self.cache[key]=pix
        return self.cache[key]
    def import_glb(self):
        self.guard();self.w._polia_flora_static=True
        try:self.w.bake()
        finally:self.w._polia_flora_static=False
    def add_validated(self):
        self.guard();p=self.w.validation
        if not p:raise ValueError('Valide um candidato estático primeiro.')
        self.refresh()
        for n,(_,path) in enumerate(self.paths):
            if path.resolve()==Path(p).resolve():
                self.library.setCurrentRow(n);self.add();self.w.workspace.setCurrentWidget(self);return
        raise ValueError('O atlas validado não pertence ao catálogo de candidatos estáticos.')
    def add(self):
        self.guard();n=self.library.currentRow()
        if n<0:return
        label,p=self.paths[n];key,a=m.asset(self.w.project,p)
        if len(self.doc['instances'])>=m.LIMIT or (key not in self.doc['assets'] and len(self.doc['assets'])>=m.MAX_ASSETS):raise ValueError('Limite de cena atingido')
        self.pixmap(key,a);self.doc['assets'][key]=a;i=len(self.doc['instances']);self.doc['instances'].append(m.new_instance(key,label.split(' • ')[0],x=min(i*5,250),height=1 if 'Robin' in label else 6));self.dirty=True;self.rebuild(i)
    def remove(self):
        self.guard();n=self.instances.currentRow()
        if n<0:return
        i=self.doc['instances'].pop(n);k=i['asset']
        if not any(j['asset']==k for j in self.doc['instances']):self.doc['assets'].pop(k);self.cache.pop(k,None)
        self.dirty=True;self.rebuild(min(n,len(self.doc['instances'])-1))
    def rebuild(self,n=-1):
        with QSignalBlocker(self.instances):
            self.instances.clear()
            for i in self.doc['instances']:self.instances.addItem(i['label']+' • '+i['id'][:6])
            self.instances.setCurrentRow(n)
        self.select(n);self.render()
    def select(self,n):
        selected=0<=n<len(self.doc['instances']);self.behavior_button.setEnabled(selected)
        for k,v in self.fields.items():
            with QSignalBlocker(v):
                v.setEnabled(selected)
                if selected:v.setValue(self.doc['instances'][n][k])
        for item in self.graphics.items():
            if type(item.data(0)) is int:item.setSelected(item.data(0)==n)
    def edit_behavior(self):
        self.guard();n=self.instances.currentRow()
        if not 0<=n<len(self.doc['instances']):return
        instance=self.doc['instances'][n];value=behavior_dialog.edit(self,instance)
        if value is not None and value!=instance.get('behavior'):
            instance['behavior']=value;self.dirty=True;self.render(fit=False)
    def change(self,*_):
        n=self.instances.currentRow()
        if n<0:return
        self.doc['instances'][n].update({k:v.value() for k,v in self.fields.items()});self.dirty=True;self.render(fit=False)
    def render(self,fit=True):
        g=self.graphics;self.view.drag=None;self.view.viewport().unsetCursor();g.clear();g.setBackgroundBrush(QColor('#24343c' if self.doc['world']['sky'] else '#101518'));pen=QPen(QColor('#50616a'));pen.setCosmetic(True)
        for n in range(-20,21,5):
            g.addLine(n*12-80,120,n*12+80,-120,pen).setZValue(-10000);g.addLine(-240+n*4,-n*6,240+n*4,-n*6,pen).setZValue(-10000)
        axis=g.addText('X →   /   Z ↗   /   Y ↑');axis.setDefaultTextColor(QColor('#b9c9ce'));axis.setPos(-230,105)
        for idx,i in sorted(enumerate(self.doc['instances']),key=lambda pair:-pair[1]['z']):
            pix=self.pixmap(i['asset'],self.doc['assets'][i['asset']]);item=g.addPixmap(pix);s=i['height']*12/max(1,pix.height());item.setScale(s);item.setPos(i['x']*12+i['z']*4-pix.width()*s/2,-i['z']*6-i['y']*12-pix.height()*s);item.setZValue(-i['z']);item.setData(0,idx);item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable,True);item.setSelected(idx==self.instances.currentRow())
        
        if fit:
            g.setSceneRect(g.itemsBoundingRect().adjusted(-25,-25,25,25));self.view.fitInView(g.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio)
        self.info.setText((self.path.name if self.path else 'Sem título')+(' *' if self.dirty else '')+f" • {len(self.doc['instances'])} instâncias")
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'view'):
            self.view.cancel_drag();self.view.fitInView(self.graphics.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio)
    def save(self,as_new=False):
        self.guard();p=None if as_new else self.path
        if p is None:
            s,_=QFileDialog.getSaveFileName(self,'Salvar cena',str(self.w.project/'Cena.polia'),'POLIA (*.polia)')
            if not s:return
            p=Path(s if s.lower().endswith('.polia') else s+'.polia')
        m.save(p,self.doc,self.w.project);self.path=p;self.dirty=False;self.render();self.w.log('system','POLIA_SCENE_SAVE_OK '+str(p))
    def open(self,path):
        self.guard()
        if not self.confirm():return
        doc=m.load(path,self.w.project);old=self.cache;self.cache={}
        try:
            for key,a in doc['assets'].items():self.pixmap(key,a)
        except Exception:self.cache=old;raise
        self.doc=doc;self.path=Path(path);self.dirty=False;self.sync_world();self.rebuild();self.w.workspace.setCurrentWidget(self);self.w.log('system','POLIA_SCENE_LOAD_OK '+str(path))

def install(w):
    c=Composer(w);w.composer=c;w.workspace.insertTab(0,c,'SCENA / Projeto');w.workspace.setCurrentWidget(c)
    from PySide6.QtGui import QAction,QKeySequence
    menu=w.menuBar().addMenu('Cena');a=QAction('Nova cena',w);a.setShortcut(QKeySequence('Ctrl+N'));a.triggered.connect(lambda:c.safe(c.new));menu.addAction(a)
    a=QAction('Inserir atlas estático validado',w);a.triggered.connect(lambda:c.safe(c.add_validated));menu.addAction(a)
    w.workspace.currentChanged.connect(lambda *_: c.refresh() if w.workspace.currentWidget() is c else None)
    w.actions['play'].setText('Play • Robin legado');w.actions['export'].setText('Exportar • legado')
    w.actions['promote'].setText('Promover atlas AVIS legado')
    return c
