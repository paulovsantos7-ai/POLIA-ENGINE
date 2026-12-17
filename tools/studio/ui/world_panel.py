from pathlib import Path
from PySide6.QtCore import QObject
from PySide6.QtWidgets import QDialog,QFormLayout,QCheckBox,QDialogButtonBox,QLabel,QComboBox,QMessageBox
from core.world_config import encode,decode,atomic,catalog
class WorldPanel(QObject):
    def __init__(self,w):
        super().__init__(w);self.w=w
        menu=w.menuBar().addMenu('Mundo')
        menu.addAction('CAELUM • Céu e nuvens',self.atmosphere)
        menu.addAction('FLORA • Templates locais',self.flora)
    def guard(self):
        if not self.w.project or self.w.runner.busy:raise ValueError('Abra a matriz e encerre o job ativo.')
        return Path(self.w.project)
    def atmosphere(self):
        try:
            root=self.guard();p=root/'host_renderer/src/polia_world.rs';s,c=decode(p.read_bytes())
            d=QDialog(self.w);d.setWindowTitle('CAELUM • Atmosfera inicial');f=QFormLayout(d)
            sky=QCheckBox('Céu procedural');sky.setChecked(s)
            clouds=QCheckBox('Nuvens procedurais');clouds.setChecked(c);clouds.setEnabled(s)
            def toggle(v):
                if not v:clouds.setChecked(False)
                clouds.setEnabled(v)
            sky.toggled.connect(toggle);f.addRow(sky);f.addRow(clouds)
            f.addRow(QLabel('Leve: céu ligado / nuvens desligadas.\nSem céu: fundo preto para diagnóstico.\nAplicado no próximo Play ou Build.\nNo jogo: N = nuvens; K = céu.'))
            b=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);b.accepted.connect(d.accept);b.rejected.connect(d.reject);f.addRow(b)
            if d.exec():
                atomic(p,encode(sky.isChecked(),clouds.isChecked()));self.w.log('system','CAELUM_WORLD_SAVED — próximo Play/Build')
        except Exception as e:self.w.err(str(e))
    def flora(self):
        try:
            root=self.guard();items=catalog(root)
            if not items:raise ValueError('Nenhum template local encontrado. Use o exportador Blender ou coloque GLBs em .studio/flora_templates.')
            d=QDialog(self.w);d.setWindowTitle('FLORA • Biblioteca de autoria');f=QFormLayout(d);box=QComboBox()
            for label,p in items:box.addItem(label+'  |  '+str(round(p.stat().st_size/1024**2,2))+' MiB',str(p))
            f.addRow('Template',box);f.addRow(QLabel('Importação estática, 512 px.\nRecurso local; confirme a licença antes de distribuir.\nNão insere automaticamente no mundo.'))
            b=QDialogButtonBox(QDialogButtonBox.StandardButton.Open|QDialogButtonBox.StandardButton.Cancel);b.accepted.connect(d.accept);b.rejected.connect(d.reject);f.addRow(b)
            if d.exec():
                self.w._polia_flora_static=True
                try:self.w.bake(Path(box.currentData()))
                finally:self.w._polia_flora_static=False
        except Exception as e:self.w.err(str(e))
def install(w):
    w._polia_world_panel=WorldPanel(w)
