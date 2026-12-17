"""Projection and direct manipulation of authored transforms; no asset ownership."""
from PySide6.QtCore import Qt, QPointF
from PySide6.QtWidgets import QGraphicsView


from core.scene_transform import translated

class SceneView(QGraphicsView):
    def __init__(self,graphics,composer):
        super().__init__(graphics);self.composer=composer;self.drag=None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton and not self.composer.w.runner.busy:
            pos=self.mapToScene(event.position().toPoint())
            for item in self.items(event.position().toPoint()):
                idx=item.data(0)
                if type(idx) is int and 0<=idx<len(self.composer.doc['instances']):
                    c=self.composer;c.instances.setCurrentRow(idx);i=c.doc['instances'][idx]
                    self.drag=(idx,item,pos,(i['x'],i['y'],i['z']),QPointF(item.pos()),bool(event.modifiers()&Qt.KeyboardModifier.ShiftModifier),bool(event.modifiers()&Qt.KeyboardModifier.ControlModifier))
                    self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor);event.accept();return
        super().mousePressEvent(event)
    def mouseMoveEvent(self,event):
        if self.drag is not None:
            idx,item,start,origin,base,alt,snap=self.drag
            delta=self.mapToScene(event.position().toPoint())-start
            x,y,z=translated(origin,delta.x(),delta.y(),alt,snap)
            ox,oy,oz=origin;item.setPos(base+QPointF((x-ox)*12+(z-oz)*4,-(z-oz)*6-(y-oy)*12))
            event.accept();return
        super().mouseMoveEvent(event)
    def mouseReleaseEvent(self,event):
        if self.drag is not None and event.button()==Qt.MouseButton.LeftButton:
            idx,item,start,origin,base,alt,snap=self.drag;self.drag=None
            self.viewport().unsetCursor();delta=self.mapToScene(event.position().toPoint())-start
            c=self.composer
            if not c.w.runner.busy and 0<=idx<len(c.doc['instances']):
                x,y,z=translated(origin,delta.x(),delta.y(),alt,snap)
                if (abs(delta.x())+abs(delta.y())>0.5) and (x,y,z)!=origin:
                    c.doc['instances'][idx].update(x=x,y=y,z=z);c.dirty=True
                c.select(idx)
            c.render(fit=False);event.accept();return
        super().mouseReleaseEvent(event)
    def cancel_drag(self):
        if self.drag is not None:
            self.drag=None;self.viewport().unsetCursor();self.composer.render(fit=False)
    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_Escape and self.drag is not None:
            self.cancel_drag();event.accept();return
        super().keyPressEvent(event)
    def wheelEvent(self,event):
        if self.drag is not None:event.accept();return
        scale=self.transform().m11();factor=1.15**(max(-4,min(4,event.angleDelta().y()/120)))
        if 0.05<=scale*factor<=50:self.scale(factor,factor)
        event.accept()
