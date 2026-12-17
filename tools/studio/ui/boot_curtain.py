"""Native Studio startup curtain; no dependency on the game or WebEngine."""
from PySide6.QtCore import Qt, QTimer, QElapsedTimer, QPropertyAnimation, QEasingCurve, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel

class BootCurtain(QWidget):
    finished = Signal()
    def __init__(self, minimum=1500, nominal=2000, fade=320):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Window)
        self.minimum, self.nominal, self.fade = minimum, nominal, fade
        self.ready = self.skipped = self.leaving = False
        self.clock = QElapsedTimer()
        self.setStyleSheet('QWidget{background:#0F1115;color:#FFFFFF;} QLabel{background:transparent;border:none;}')
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        layout = QVBoxLayout(self); layout.setContentsMargins(48,48,48,32); layout.addStretch(3)
        def label(text, style):
            w=QLabel(text); w.setAlignment(Qt.AlignmentFlag.AlignCenter); w.setStyleSheet(style); layout.addWidget(w); return w
        label('POLIGLOTA', 'font-size:48px;font-weight:700;')
        label('S T U D I O   /   C H R O N O S', 'font-size:15px;color:#B4BBC8;')
        layout.addSpacing(32)
        self.status=label('Inicializando interface…', 'font-size:13px;color:#B4BBC8;')
        layout.addStretch(3)
        label('POLIGLOTA ENGINEERING  ·  APPEARANCE 01', 'font-size:11px;color:#858C99;')
        self.timer=QTimer(self); self.timer.setInterval(25); self.timer.timeout.connect(self.check)
    def start(self):
        self.clock.start(); self.showFullScreen(); self.raise_(); self.activateWindow(); self.setFocus(); self.timer.start()
    def mark_ready(self):
        self.ready=True; self.status.setText('Pronto · clique ou pressione uma tecla para continuar'); self.check()
    def request_skip(self):
        self.skipped=True; self.check()
    def check(self):
        if not self.ready or self.leaving or not self.clock.isValid(): return
        elapsed=self.clock.elapsed()
        if elapsed >= self.nominal or (self.skipped and elapsed >= self.minimum):
            self.leaving=True; self.timer.stop()
            self.anim=QPropertyAnimation(self,b'windowOpacity',self); self.anim.setDuration(self.fade)
            self.anim.setStartValue(1.0); self.anim.setEndValue(0.0); self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self.anim.finished.connect(self.complete); self.anim.start()
    def complete(self):
        self.hide(); self.finished.emit(); self.close()
    def mousePressEvent(self,event): self.request_skip(); event.accept()
    def keyPressEvent(self,event): self.request_skip(); event.accept()
    def closeEvent(self,event):
        if not self.leaving: event.ignore(); return
        event.accept()
    def abort(self):
        self.timer.stop(); self.leaving=True; self.close()

def launch(app, factory, on_error):
    """Paint first, construct main window afterwards, never hide initialization errors."""
    app.setQuitOnLastWindowClosed(False)
    curtain=BootCurtain(); state={}
    def initialize():
        try:
            w=factory(); state['window']=w; w.setEnabled(False); w.show(); curtain.raise_(); curtain.mark_ready()
        except Exception as exc:
            curtain.abort()
            try: on_error(exc)
            finally: app.exit(1)
    def release():
        w=state['window']; w.setEnabled(True); w.raise_(); w.activateWindow(); app.setQuitOnLastWindowClosed(True)
    curtain.finished.connect(release); curtain.start(); QTimer.singleShot(50, initialize)
    return app.exec()
