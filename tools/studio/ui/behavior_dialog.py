"""Edit one entity's behavior transactionally. No rendering or file I/O."""
from PySide6.QtWidgets import QDialog,QFormLayout,QCheckBox,QDoubleSpinBox,QDialogButtonBox,QLabel
from core.scene_behavior import of,validate

def edit(parent,instance):
    current=of(instance); dialog=QDialog(parent);dialog.setWindowTitle('ANIMA • Comportamento');layout=QFormLayout(dialog)
    control=QCheckBox('Controlável pelo jogador');control.setChecked(current['controlled']);layout.addRow(control)
    speed=QDoubleSpinBox();speed.setRange(.25,30);speed.setDecimals(2);speed.setSingleStep(.5);speed.setSuffix(' m/s');speed.setValue(current['speed']);layout.addRow('Velocidade',speed)
    rate=QDoubleSpinBox();rate.setRange(0,2);rate.setDecimals(2);rate.setSingleStep(.05);rate.setSuffix(' ×');rate.setValue(current['animation_rate']);layout.addRow('Animação (0 = pausa)',rate)
    speed.setEnabled(control.isChecked());control.toggled.connect(speed.setEnabled)
    note=QLabel('WASD / Q/E: mover • Tab: alternar ator.');note.setWordWrap(True);layout.addRow(note)
    buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);layout.addRow(buttons)
    if dialog.exec()!=QDialog.DialogCode.Accepted:return None
    return validate(dict(controlled=control.isChecked(),speed=speed.value(),animation_rate=rate.value()))
