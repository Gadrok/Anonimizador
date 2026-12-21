"""Revisión de dos documentos homónimos sin cambiar los ajustes del usuario."""
import os
from pathlib import Path
import subprocess
import sys
import unittest


class Revision(unittest.TestCase):
    def test_revision_aislada_y_reanalisis(self):
        app = str(Path(__file__).resolve().parents[1] / "app")
        codigo = """
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings, Qt, QThread
from anonimizador import gui
a = QApplication([])
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    ajustes = QSettings(str(base/'prueba.ini'), QSettings.IniFormat)
    with patch.object(gui, 'QSettings', return_value=ajustes):
        v = gui.Ventana()
    v.chips['nombre'].setChecked(False)
    v.chk_revisar.setChecked(True)
    for carpeta in ('uno', 'dos'):
        (base/carpeta).mkdir()
        (base/carpeta/'igual.txt').write_text('Dato reservado. DNI 12345678Z')
    (base/'~$bloqueado.docx').touch()
    v.anadir_archivos([tmp])
    assert len(v.archivos) == 2

    def esperar():
        limite = time.monotonic()+15
        while v._en_curso and time.monotonic() < limite:
            a.processEvents()
            time.sleep(.005)
        assert not v._en_curso
        a.processEvents()

    v.analizar()
    esperar()
    assert v.pila.currentIndex() == 1
    padre = v.arbol.topLevelItem(0)
    v.arbol.setCurrentItem(padre.child(0))
    assert 'reservado' in v.contexto.text()
    v.filtro.setText('ausente')
    assert padre.isHidden()
    v.filtro.clear()
    padre.setCheckState(0,Qt.Unchecked)
    assert len(v._excluidos()) == 1
    v.txt_nuevo.setText('reservado')
    v._anadir_termino()
    esperar()
    assert len(v._excluidos()) == 1
    v.generar()
    esperar()
    assert len(v.salidas) == 2
    textos = [Path(p).read_text(encoding='utf-8') for p in v.salidas]
    assert sum('12345678Z' in t for t in textos) == 1
    assert all('reservado' not in t for t in textos)
    v.close()
"""
        r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=app))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
