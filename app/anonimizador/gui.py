"""Interfaz gráfica del Anonimizador (PySide6)."""

import os
import subprocess
import sys
import threading
import time
import traceback
from typing import Dict, List, Optional, Set, Tuple

from PySide6.QtCore import QEvent, QObject, QSettings, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit,
                               QProgressBar, QPushButton, QScrollArea, QSizePolicy, QStackedWidget,
                               QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from . import AUTOR, CARGO, FECHA_VERSION, ORGANISMO, __version__
from .categorias import CATEGORIAS

# Importaciones diferidas (Python 3.15, PEP 810): PDF, imágenes, OCR, Word y el modelo de lenguaje
# no se cargan al abrir la app, sino la primera vez que hacen falta (o en la precarga en segundo plano).
lazy from . import documentos as D
lazy from . import ocr
lazy from .detector import Detector

RECURSOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recursos")


def _estilo() -> str:
    check = os.path.join(RECURSOS, "check.png").replace("\\", "/")
    estilo = f"""
    QWidget {{ color: #1d1d1f; font-size: 13px; }}
    QMainWindow, #fondo {{ background: #f5f5f3; }}
    QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
    #titulo {{ font-size: 26px; font-weight: 600; letter-spacing: -0.3px; }}
    #subtitulo {{ color: #55555a; font-size: 13px; }}
    #seccion {{ color: #55555a; font-size: 12px; font-weight: 600; letter-spacing: 0.8px; }}
    #pie {{ color: #57575c; font-size: 12px; }}
    #barra {{ background: #f5f5f3; border-top: 1px solid #e5e5e0; }}
    QPushButton#autor {{ border: none; background: transparent; color: #57575c; font-size: 12px;
                         text-align: left; padding: 2px 0; }}
    QPushButton#autor:hover {{ color: #1d1d1f; }}
    #tarjeta {{ background: #ffffff; border: 1px solid #e5e5e0; border-radius: 14px; }}
    #zona {{ background: #ffffff; border: 1.5px dashed #c9c9c4; border-radius: 16px; }}
    #zona[activa="true"] {{ background: #fafaf7; border-color: #1d1d1f; }}
    #zonaTitulo {{ font-size: 15px; font-weight: 600; }}
    #zonaTexto {{ color: #55555a; }}
    #archivo {{ background: #f5f5f3; border-radius: 8px; }}
    #archivoNombre {{ font-size: 12.5px; }}
    #archivoInfo {{ color: #57575c; font-size: 12px; }}
    QPushButton#quitar {{ border: none; color: #57575c; font-size: 15px; padding: 0 6px; background: transparent; }}
    QPushButton#quitar:hover {{ color: #1d1d1f; }}
    QPushButton#chip {{ background: #ffffff; border: 1px solid #dcdcd7; border-radius: 15px;
                        padding: 6px 14px; color: #3a3a3c; }}
    QPushButton#chip:hover {{ border-color: #a1a1a6; }}
    QPushButton#chip:checked {{ background: #1d1d1f; border-color: #1d1d1f; color: #ffffff; }}
    QPushButton#primario {{ background: #1d1d1f; color: #ffffff; border: none; border-radius: 10px;
                            padding: 10px 22px; font-weight: 600; font-size: 13.5px; }}
    QPushButton#primario:hover {{ background: #3a3a3c; }}
    QPushButton#primario:disabled {{ background: #c7c7cc; color: #f2f2f7; }}
    QPushButton#secundario {{ background: #ffffff; color: #1d1d1f; border: 1px solid #dcdcd7; border-radius: 10px;
                              padding: 9px 18px; }}
    QPushButton#secundario:hover {{ border-color: #a1a1a6; }}
    QPushButton#enlace {{ border: none; background: transparent; color: #55555a; padding: 4px; }}
    QPushButton#enlace:hover {{ color: #1d1d1f; }}
    QToolButton#desplegable {{ border: none; background: transparent; color: #3a3a3c; font-weight: 600; padding: 2px 0; }}
    QCheckBox {{ spacing: 9px; }}
    QCheckBox::indicator, QTreeView::indicator {{ width: 16px; height: 16px; border-radius: 4px;
                          border: 1px solid #c7c7cc; background: #ffffff; }}
    QCheckBox::indicator:checked, QTreeView::indicator:checked {{ background: #1d1d1f; border-color: #1d1d1f;
                          image: url("{check}"); }}
    QTreeView::indicator:indeterminate {{ background: #57575c; border-color: #57575c; }}
    QPlainTextEdit, QLineEdit {{ background: #ffffff; border: 1px solid #dcdcd7; border-radius: 8px; padding: 6px 8px;
                                 selection-background-color: #d0d0cc; selection-color: #1d1d1f; }}
    QPlainTextEdit:focus, QLineEdit:focus {{ border-color: #1d1d1f; }}
    QProgressBar {{ background: #e5e5e0; border: none; border-radius: 3px; height: 6px; }}
    QProgressBar::chunk {{ background: #1d1d1f; border-radius: 3px; }}
    QTreeWidget {{ background: #ffffff; border: 1px solid #e5e5e0; border-radius: 12px; padding: 6px;
                   alternate-background-color: #fafaf8; outline: 0; }}
    QTreeWidget::item {{ padding: 5px 2px; border: none; }}
    QTreeWidget::item:selected {{ background: #ececea; color: #1d1d1f; }}
    QHeaderView::section {{ background: #ffffff; color: #57575c; border: none; border-bottom: 1px solid #ececea;
                            padding: 4px 6px; font-size: 12px; font-weight: 600; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: #d1d1cc; border-radius: 4px; min-height: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QMessageBox {{ background: #ffffff; }}
    #exito {{ font-size: 40px; }}
    #aviso {{ color: #8a5a00; background: #fff7e6; border-radius: 8px; padding: 8px 10px; font-size: 12px; }}
    """
    app = QApplication.instance()
    if app and app.styleHints().colorScheme() == Qt.ColorScheme.Dark:
        colores = {"#1d1d1f": "#f2f2f4", "#ffffff": "#232326", "#f5f5f3": "#18181b",
                   "#57575c": "#c0c0c6", "#55555a": "#ccccd1", "#3a3a3c": "#dedee2",
                   "#e5e5e0": "#39393d", "#dcdcd7": "#505055", "#ececea": "#38383d",
                   "#fafaf7": "#303035", "#fff7e6": "#423416", "#8a5a00": "#ffe0a2"}
        for claro, oscuro in colores.items():
            estilo = estilo.replace(claro, oscuro)
        estilo += "QCheckBox::indicator:checked, QTreeView::indicator:checked {background: #385fa3;}"
    return estilo


# ====================================================================== trabajos

class Trabajador(QObject):
    progreso = Signal(float, str)
    terminado = Signal(object)
    fallo = Signal(str)

    def __init__(self, funcion):
        super().__init__()
        self._funcion = funcion
        self.cancelar = False

    def ejecutar(self):
        try:
            resultado = self._funcion(self)
            self.terminado.emit(resultado)
        except D.Cancelado:
            self.terminado.emit(None)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self.fallo.emit(str(e) or e.__class__.__name__)


# ====================================================================== widgets

class ZonaArrastre(QFrame):
    archivos_soltados = Signal(list)
    clic = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("zona")
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(150)
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(6)
        icono = QLabel()
        icono.setAlignment(Qt.AlignCenter)
        pix = QIcon(os.path.join(RECURSOS, "icono.png")).pixmap(46, 46)
        icono.setPixmap(pix)
        t1 = QLabel("Arrastra aquí tus documentos")
        t1.setObjectName("zonaTitulo")
        t1.setAlignment(Qt.AlignCenter)
        t2 = QLabel("o haz clic para elegirlos  ·  PDF, escaneos, imágenes, Word, Excel, ODT y texto")
        t2.setObjectName("zonaTexto")
        t2.setAlignment(Qt.AlignCenter)
        for w in (icono, t1, t2):
            lay.addWidget(w)

    def _activa(self, valor: bool):
        self.setProperty("activa", "true" if valor else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, e):
        self.clic.emit()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self._activa(True)

    def dragLeaveEvent(self, e):
        self._activa(False)

    def dropEvent(self, e):
        self._activa(False)
        rutas = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        self.archivos_soltados.emit(rutas)


class FilaArchivo(QFrame):
    quitar = Signal(str)

    def __init__(self, ruta: str):
        super().__init__()
        self.setObjectName("archivo")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 7, 6, 7)
        col = QVBoxLayout()
        col.setSpacing(1)
        nombre = QLabel(os.path.basename(ruta))
        nombre.setObjectName("archivoNombre")
        try:
            tam = os.path.getsize(ruta)
            info = f"{tam / 1024:.0f} KB" if tam < 1024 * 1024 else f"{tam / 1024 / 1024:.1f} MB"
        except OSError:
            info = ""
        tipo = {"pdf": "PDF", "imagen": "Imagen", "docx": "Word", "xlsx": "Excel", "odt": "OpenDocument", "plano": "Texto"}.get(D.tipo_de(ruta) or "", "")
        inf = QLabel(f"{tipo}  ·  {info}  ·  {os.path.dirname(ruta)}")
        inf.setObjectName("archivoInfo")
        col.addWidget(nombre)
        col.addWidget(inf)
        lay.addLayout(col, 1)
        b = QPushButton("×")
        b.setObjectName("quitar")
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda: self.quitar.emit(ruta))
        lay.addWidget(b)


def _caja(padre, titulo: str, texto: str, icono=QMessageBox.Information) -> QMessageBox:
    """Cuadro de mensaje dibujado por Qt (no el NSAlert nativo).

    En macOS 27.0.x el diálogo nativo puede cerrarse de golpe al dibujar su icono; el
    dibujado por Qt evita ese fallo y se ve igual en Mac y en Windows."""
    caja = QMessageBox(padre)
    caja.setOption(QMessageBox.Option.DontUseNativeDialog, True)
    caja.setIcon(icono)
    caja.setWindowTitle(titulo)
    caja.setText(texto)
    return caja


def _etiqueta(texto: str, nombre: str) -> QLabel:
    l = QLabel(texto)
    l.setObjectName(nombre)
    l.setWordWrap(True)
    return l


# ====================================================================== ventana

class Ventana(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Anonimizador")
        self.resize(780, 820)
        self.setMinimumSize(640, 600)
        self.setAcceptDrops(True)
        self.ajustes = QSettings("Anonimizador", "Anonimizador")
        self.archivos: List[str] = []
        self.documentos = []  # documentos analizados (documentos.Documento)
        self.errores: List[Tuple[str, str]] = []
        self._hilo: Optional[QThread] = None
        self._trabajador: Optional[Trabajador] = None
        self._en_curso = False

        self.pila = QStackedWidget()
        self.pila.setObjectName("fondo")
        self.setCentralWidget(self.pila)
        self.pila.addWidget(self._vista_inicio())
        self.pila.addWidget(self._vista_revision())
        self.pila.addWidget(self._vista_resultado())
        self._cargar_ajustes()
        self._actualizar_lista()
        accion = QAction("Acerca de Anonimizador", self)
        accion.setMenuRole(QAction.AboutRole)
        # Igual que after_idle en Tkinter: el diálogo se abre cuando el menú ya se ha cerrado
        # (evita bloqueos de menús que abren diálogos en macOS 27).
        accion.triggered.connect(lambda: QTimer.singleShot(0, self.acerca_de))
        self.menuBar().addMenu("Ayuda").addAction(accion)
        if sys.platform != "darwin":
            self.menuBar().setVisible(False)

    # ------------------------------------------------------------ vista 1
    def _vista_inicio(self) -> QWidget:
        raiz = QWidget()
        externo = QVBoxLayout(raiz)
        externo.setContentsMargins(0, 0, 0, 0)
        externo.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        cont = QWidget()
        lay = QVBoxLayout(cont)
        lay.setContentsMargins(36, 30, 36, 18)
        lay.setSpacing(14)

        lay.addWidget(_etiqueta("Anonimizador", "titulo"))
        lay.addWidget(_etiqueta("Oculta datos personales en PDF (también escaneados), imágenes, Word, Excel, ODT y texto. "
                                f"Todo se procesa en {'este Mac' if sys.platform == 'darwin' else 'este equipo'}, sin conexión a internet.", "subtitulo"))
        lay.addSpacing(4)

        self.zona = ZonaArrastre()
        self.zona.archivos_soltados.connect(self.anadir_archivos)
        self.zona.clic.connect(self.elegir_archivos)
        lay.addWidget(self.zona)

        self.lista = QVBoxLayout()
        self.lista.setSpacing(6)
        lay.addLayout(self.lista)

        lay.addSpacing(6)
        lay.addWidget(_etiqueta("QUÉ OCULTAR", "seccion"))
        chips = QWidget()
        rejilla = QGridLayout(chips)
        rejilla.setContentsMargins(0, 0, 0, 0)
        rejilla.setHorizontalSpacing(8)
        rejilla.setVerticalSpacing(8)
        self.chips: Dict[str, QPushButton] = {}
        visibles = [k for k in CATEGORIAS if k != "personalizado"]
        for i, clave in enumerate(visibles):
            b = QPushButton(CATEGORIAS[clave][0])
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(CATEGORIAS[clave][2])
            self.chips[clave] = b
            rejilla.addWidget(b, i // 3, i % 3)
        lay.addWidget(chips)

        # opciones avanzadas
        self.boton_avanzado = QToolButton()
        self.boton_avanzado.setObjectName("desplegable")
        self.boton_avanzado.setText("Opciones avanzadas")
        self.boton_avanzado.setCheckable(True)
        self.boton_avanzado.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.boton_avanzado.setArrowType(Qt.RightArrow)
        self.boton_avanzado.setCursor(Qt.PointingHandCursor)
        self.boton_avanzado.toggled.connect(self._alternar_avanzado)
        lay.addSpacing(4)
        lay.addWidget(self.boton_avanzado)

        self.panel_avanzado = QFrame()
        self.panel_avanzado.setObjectName("tarjeta")
        pa = QVBoxLayout(self.panel_avanzado)
        pa.setContentsMargins(18, 16, 18, 16)
        pa.setSpacing(10)
        dos = QHBoxLayout()
        dos.setSpacing(14)
        c1 = QVBoxLayout()
        c1.addWidget(_etiqueta("Ocultar siempre (uno por línea)", "subtitulo"))
        self.txt_ocultar = QPlainTextEdit()
        self.txt_ocultar.setPlaceholderText("p. ej. Calle del Sol\nnº de expediente concreto")
        self.txt_ocultar.setFixedHeight(84)
        c1.addWidget(self.txt_ocultar)
        c2 = QVBoxLayout()
        c2.addWidget(_etiqueta("No ocultar nunca (uno por línea)", "subtitulo"))
        self.txt_conservar = QPlainTextEdit()
        self.txt_conservar.setPlaceholderText("p. ej. nombre del Alcalde\nnombre de la Secretaria General")
        self.txt_conservar.setFixedHeight(84)
        c2.addWidget(self.txt_conservar)
        dos.addLayout(c1)
        dos.addLayout(c2)
        pa.addLayout(dos)
        self.chk_revisar = QCheckBox("Revisar lo encontrado antes de generar los documentos")
        self.chk_buscable = QCheckBox("Mantener el texto seleccionable en los PDF escaneados")
        self.chk_imagenes = QCheckBox("Leer también las imágenes incrustadas en PDF digitales")
        self.chk_forzar = QCheckBox("Forzar OCR en todas las páginas (más lento)")
        self.chk_renombrar = QCheckBox("Usar nombres neutros para las copias (Documento_anonimizado)")
        for c in (self.chk_renombrar, self.chk_revisar, self.chk_buscable, self.chk_imagenes, self.chk_forzar):
            pa.addWidget(c)
        fila = QHBoxLayout()
        self.lbl_salida = _etiqueta("Se guardarán junto al original, con el sufijo «_anonimizado».", "subtitulo")
        fila.addWidget(self.lbl_salida, 1)
        b_carpeta = QPushButton("Elegir carpeta…")
        b_carpeta.setObjectName("enlace")
        b_carpeta.setCursor(Qt.PointingHandCursor)
        b_carpeta.clicked.connect(self._elegir_carpeta)
        fila.addWidget(b_carpeta)
        self.b_carpeta_reset = QPushButton("Junto al original")
        self.b_carpeta_reset.setObjectName("enlace")
        self.b_carpeta_reset.setCursor(Qt.PointingHandCursor)
        self.b_carpeta_reset.clicked.connect(lambda: self._fijar_carpeta(None))
        fila.addWidget(self.b_carpeta_reset)
        pa.addLayout(fila)
        fila_diag = QHBoxLayout()
        fila_diag.addWidget(_etiqueta("¿Problemas con documentos escaneados?", "subtitulo"), 1)
        b_diag = QPushButton("Comprobar el OCR")
        b_diag.setObjectName("enlace")
        b_diag.setCursor(Qt.PointingHandCursor)
        b_diag.clicked.connect(self._diagnostico)
        fila_diag.addWidget(b_diag)
        pa.addLayout(fila_diag)
        self.panel_avanzado.setVisible(False)
        lay.addWidget(self.panel_avanzado)
        lay.addStretch(1)

        scroll.setWidget(cont)
        externo.addWidget(scroll, 1)

        # barra inferior
        barra = QFrame()
        barra.setObjectName("barra")
        bl = QHBoxLayout(barra)
        bl.setContentsMargins(36, 14, 36, 16)
        self.pie = QPushButton(f"Creado por {AUTOR}\n{CARGO} · {ORGANISMO}")
        self.pie.setObjectName("autor")
        self.pie.setCursor(Qt.PointingHandCursor)
        self.pie.setToolTip("Información de la aplicación y versión")
        self.pie.clicked.connect(self.acerca_de)
        bl.addWidget(self.pie, 0, Qt.AlignLeft | Qt.AlignVCenter)
        bl.addStretch(1)
        self.zona_progreso = QWidget()
        zp = QVBoxLayout(self.zona_progreso)
        zp.setContentsMargins(0, 0, 0, 0)
        zp.setSpacing(5)
        self.lbl_progreso = _etiqueta("", "pie")
        self.barra_progreso = QProgressBar()
        self.barra_progreso.setTextVisible(False)
        self.barra_progreso.setRange(0, 1000)
        self.barra_progreso.setFixedHeight(6)
        zp.addWidget(self.lbl_progreso)
        zp.addWidget(self.barra_progreso)
        self.zona_progreso.setVisible(False)
        bl.addWidget(self.zona_progreso, 1)
        self.b_cancelar = QPushButton("Cancelar")
        self.b_cancelar.setObjectName("secundario")
        self.b_cancelar.setVisible(False)
        self.b_cancelar.clicked.connect(self._cancelar)
        bl.addWidget(self.b_cancelar)
        self.b_analizar = QPushButton("Analizar")
        self.b_analizar.setObjectName("primario")
        self.b_analizar.setCursor(Qt.PointingHandCursor)
        self.b_analizar.clicked.connect(self.analizar)
        bl.addWidget(self.b_analizar)
        externo.addWidget(barra)
        return raiz

    # ------------------------------------------------------------ vista 2
    def _vista_revision(self) -> QWidget:
        raiz = QWidget()
        lay = QVBoxLayout(raiz)
        lay.setContentsMargins(36, 30, 36, 18)
        lay.setSpacing(12)
        lay.addWidget(_etiqueta("Revisa lo encontrado", "titulo"))
        self.lbl_resumen = _etiqueta("", "subtitulo")
        lay.addWidget(self.lbl_resumen)
        self.avisos_revision = _etiqueta("", "aviso")
        self.avisos_revision.setVisible(False)
        lay.addWidget(self.avisos_revision)

        self.arbol = QTreeWidget()
        self.arbol.setColumnCount(2)
        self.arbol.setHeaderLabels(["DATO", "VECES"])
        self.arbol.header().setStretchLastSection(False)
        self.arbol.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.arbol.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.arbol.setAlternatingRowColors(False)
        self.arbol.setRootIsDecorated(True)
        self.arbol.setUniformRowHeights(True)
        self.filtro = QLineEdit()
        self.filtro.setPlaceholderText("Filtrar por documento, categoría o dato")
        self.filtro.textChanged.connect(self._filtrar)
        lay.addWidget(self.filtro)
        self.arbol.currentItemChanged.connect(self._contexto)
        self.arbol.itemDoubleClicked.connect(self._previsualizar)
        lay.addWidget(self.arbol, 1)
        self.contexto = _etiqueta("Selecciona un dato para ver su contexto. Doble clic para ampliar.", "subtitulo")
        self.contexto.setTextFormat(Qt.PlainText)
        lay.addWidget(self.contexto)

        fila = QHBoxLayout()
        self.txt_nuevo = QLineEdit()
        self.txt_nuevo.setPlaceholderText("¿Falta algo? Escribe un texto para ocultarlo también")
        self.txt_nuevo.returnPressed.connect(self._anadir_termino)
        fila.addWidget(self.txt_nuevo, 1)
        b = QPushButton("Añadir")
        b.setObjectName("secundario")
        b.clicked.connect(self._anadir_termino)
        fila.addWidget(b)
        lay.addLayout(fila)

        barra = QHBoxLayout()
        barra.setContentsMargins(0, 8, 0, 0)
        self.lbl_progreso_rev = _etiqueta("", "pie")
        barra.addWidget(self.lbl_progreso_rev, 1)
        self.volver = volver = QPushButton("Volver")
        volver.setObjectName("secundario")
        volver.clicked.connect(lambda: self.pila.setCurrentIndex(0))
        barra.addWidget(volver)
        self.detener = QPushButton("Detener")
        self.detener.clicked.connect(self._cancelar)
        self.detener.hide()
        barra.addWidget(self.detener)
        self.b_generar = QPushButton("Generar documentos anonimizados")
        self.b_generar.setObjectName("primario")
        self.b_generar.setCursor(Qt.PointingHandCursor)
        self.b_generar.clicked.connect(self.generar)
        barra.addWidget(self.b_generar)
        lay.addLayout(barra)
        return raiz

    # ------------------------------------------------------------ vista 3
    def _vista_resultado(self) -> QWidget:
        raiz = QWidget()
        lay = QVBoxLayout(raiz)
        lay.setContentsMargins(36, 40, 36, 24)
        lay.setSpacing(12)
        self.lbl_exito_icono = _etiqueta("✓", "exito")
        lay.addWidget(self.lbl_exito_icono)
        self.lbl_exito = _etiqueta("Listo", "titulo")
        lay.addWidget(self.lbl_exito)
        self.lbl_exito_sub = _etiqueta("", "subtitulo")
        lay.addWidget(self.lbl_exito_sub)
        self.lista_resultado = QVBoxLayout()
        self.lista_resultado.setSpacing(6)
        lay.addLayout(self.lista_resultado)
        self.avisos_resultado = _etiqueta("", "aviso")
        self.avisos_resultado.setVisible(False)
        lay.addWidget(self.avisos_resultado)
        nota = _etiqueta("Consejo: abre cada documento y compruébalo antes de enviarlo. La detección automática "
                         "puede omitir datos. Comprueba especialmente firmas, sellos, rostros y códigos.",
                         "pie")
        lay.addWidget(nota)
        lay.addStretch(1)
        barra = QHBoxLayout()
        barra.addStretch(1)
        otra = QPushButton("Anonimizar otros documentos")
        otra.setObjectName("secundario")
        otra.clicked.connect(self._reiniciar)
        barra.addWidget(otra)
        self.b_finder = QPushButton("Mostrar en Finder" if sys.platform == "darwin" else "Mostrar en la carpeta")
        self.b_finder.setObjectName("primario")
        self.b_finder.clicked.connect(self._mostrar_en_finder)
        barra.addWidget(self.b_finder)
        lay.addLayout(barra)
        self.salidas: List[str] = []
        return raiz

    # ------------------------------------------------------------ ajustes
    def _cargar_ajustes(self):
        s = self.ajustes
        cats = s.value("categorias")
        if isinstance(cats, str):
            cats = [cats]
        if cats is not None:
            for k, b in self.chips.items():
                b.setChecked(k in cats or (k in {"csv", "nrp"} and not s.contains("categorias140")))
        self.txt_ocultar.setPlainText(s.value("ocultar", "") or "")
        self.txt_conservar.setPlainText(s.value("conservar", "") or "")

        def b(clave, defecto):
            v = s.value(clave, defecto)
            return v if isinstance(v, bool) else str(v).lower() == "true"
        self.chk_renombrar.setChecked(b("renombrar", True))
        self.chk_revisar.setChecked(b("revisar", True))
        self.chk_buscable.setChecked(b("buscable", True))
        self.chk_imagenes.setChecked(b("imagenes", True))
        self.chk_forzar.setChecked(b("forzar", False))
        self._fijar_carpeta(s.value("carpeta") or None)
        self.motor_ocr = None  # se averigua en segundo plano tras mostrar la ventana

    def _guardar_ajustes(self):
        s = self.ajustes
        s.setValue("categorias140", True)
        s.setValue("renombrar", self.chk_renombrar.isChecked())
        s.setValue("categorias", [k for k, b in self.chips.items() if b.isChecked()] or [""])
        s.setValue("ocultar", self.txt_ocultar.toPlainText())
        s.setValue("conservar", self.txt_conservar.toPlainText())
        s.setValue("revisar", self.chk_revisar.isChecked())
        s.setValue("buscable", self.chk_buscable.isChecked())
        s.setValue("imagenes", self.chk_imagenes.isChecked())
        s.setValue("forzar", self.chk_forzar.isChecked())
        s.setValue("carpeta", self.carpeta or "")

    def closeEvent(self, e):
        if self._en_curso:
            self._cancelar()
            e.ignore()
            return
        self._guardar_ajustes()
        super().closeEvent(e)

    def preparar_en_segundo_plano(self):
        """Tareas de preparación que no deben retrasar la aparición de la ventana."""
        nombres = self.chips["nombre"].isChecked()
        def tarea():
            inicio = time.perf_counter()
            try:
                self.motor_ocr = ocr.motor_disponible() or ""
                import PIL.Image  # noqa: F401  (librerías de documentos listas para el primer análisis)
                import pymupdf  # noqa: F401
                if nombres:
                    from . import detector
                    detector.precargar_modelo()
                print(f"Precarga terminada en {time.perf_counter() - inicio:.2f} s", flush=True)
            except Exception:  # noqa: BLE001  (la precarga es opcional)
                traceback.print_exc()
        threading.Thread(target=tarea, name="precarga", daemon=True).start()

    def acerca_de(self):
        caja = _caja(self, "Acerca de Anonimizador", "")
        caja.setIconPixmap(QIcon(os.path.join(RECURSOS, "icono.png")).pixmap(72, 72))
        caja.setText(f"<b style='font-size:15px'>Anonimizador</b><br>Versión {__version__} ({FECHA_VERSION})")
        caja.setInformativeText(
            f"Creado por <b>{AUTOR}</b><br>{CARGO}<br>{ORGANISMO}<br><br>"
            "Oculta datos personales en PDF, documentos escaneados, imágenes, Word, Excel, ODT y texto. "
            "Todo se procesa en este equipo, sin conexión a internet.<br><br>"
            f"<span style='color:#57575c'>Motor de OCR: {self.motor_ocr or ('comprobando…' if self.motor_ocr is None else 'no disponible')}"
            f" · Python {sys.version.split()[0]}</span>")
        caja.setStandardButtons(QMessageBox.Ok)
        caja.exec()

    def _diagnostico(self):
        from . import diagnostico
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            texto = diagnostico.informe()
        finally:
            QApplication.restoreOverrideCursor()
        QApplication.clipboard().setText(texto)
        print(texto, flush=True)
        caja = _caja(self, "Comprobación del OCR", "")
        caja.setText("Resultado de la comprobación (ya copiado al portapapeles):")
        caja.setInformativeText(texto)
        caja.exec()

    def _alternar_avanzado(self, abierto: bool):
        self.panel_avanzado.setVisible(abierto)
        self.boton_avanzado.setArrowType(Qt.DownArrow if abierto else Qt.RightArrow)

    def _elegir_carpeta(self):
        c = QFileDialog.getExistingDirectory(self, "Carpeta donde guardar los documentos anonimizados")
        if c:
            self._fijar_carpeta(c)

    def _fijar_carpeta(self, carpeta: Optional[str]):
        self.carpeta = carpeta if carpeta and os.path.isdir(carpeta) else None
        if self.carpeta:
            self.lbl_salida.setText(f"Se guardarán en: {self.carpeta}")
        else:
            self.lbl_salida.setText("Se guardarán junto al original, con el sufijo «_anonimizado».")
        self.b_carpeta_reset.setVisible(bool(self.carpeta))

    # ------------------------------------------------------------ archivos
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and self.pila.currentIndex() == 0:
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.anadir_archivos([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def elegir_archivos(self):
        filtro = "Documentos (*.pdf *.jpg *.jpeg *.png *.tif *.tiff *.bmp *.webp *.docx *.xlsx *.odt *.txt *.md *.csv)"
        rutas, _ = QFileDialog.getOpenFileNames(self, "Elige los documentos", "", filtro)
        self.anadir_archivos(rutas)

    def anadir_archivos(self, rutas: List[str]):
        if self.pila.currentIndex() == 2:
            self._reiniciar()
        elif self.pila.currentIndex() != 0 or self.zona_progreso.isVisible():
            return
        rechazados = []
        for r in rutas:
            if os.path.isdir(r):
                for raiz, _, nombres in os.walk(r):
                    for n in sorted(nombres):
                        p = os.path.join(raiz, n)
                        if not n.startswith(("~$", ".~lock.")) and D.tipo_de(p) and "_anonimizado" not in n and p not in self.archivos:
                            self.archivos.append(p)
                continue
            if os.path.basename(r).startswith(("~$", ".~lock.")):
                continue
            if D.tipo_de(r) and r not in self.archivos:
                self.archivos.append(r)
            elif not D.tipo_de(r):
                rechazados.append(os.path.basename(r))
        self._actualizar_lista()
        if rechazados:
            _caja(self, "Formato no admitido",
                  "No se pueden procesar:\n" + "\n".join(rechazados[:10]) +
                  "\n\nFormatos admitidos: PDF, JPG, PNG, TIFF, BMP, WEBP, DOCX, XLSX, ODT, TXT, MD y CSV.").exec()

    def _quitar(self, ruta: str):
        if ruta in self.archivos:
            self.archivos.remove(ruta)
        self._actualizar_lista()

    def _actualizar_lista(self):
        while self.lista.count():
            w = self.lista.takeAt(0).widget()
            if w:
                w.deleteLater()
        for r in self.archivos:
            f = FilaArchivo(r)
            f.quitar.connect(self._quitar)
            self.lista.addWidget(f)
        n = len(self.archivos)
        self.b_analizar.setEnabled(n > 0)
        self.b_analizar.setText("Analizar" if n <= 1 else f"Analizar {n} documentos")
        self.zona.setMinimumHeight(150 if n == 0 else 110)

    # ------------------------------------------------------------ procesos
    def _configuracion(self):
        cats = {k for k, b in self.chips.items() if b.isChecked()}
        ocultar = [l for l in self.txt_ocultar.toPlainText().splitlines() if l.strip()]
        if ocultar:
            cats.add("personalizado")
        conservar = [l for l in self.txt_conservar.toPlainText().splitlines() if l.strip()]
        return cats, ocultar, conservar

    def _opciones(self) -> D.Opciones:
        return D.Opciones(renombrar=self.chk_renombrar.isChecked(), forzar_ocr=self.chk_forzar.isChecked(), pdf_buscable=self.chk_buscable.isChecked(),
                          ocr_imagenes_incrustadas=self.chk_imagenes.isChecked(), carpeta_salida=self.carpeta)

    def _ocupado(self, si: bool, texto: str = ""):
        self._en_curso = si
        self.volver.setVisible(not si)
        self.detener.setVisible(si)
        self.panel_avanzado.setEnabled(not si)
        for boton in self.chips.values():
            boton.setEnabled(not si)
        self.arbol.setEnabled(not si)
        self.txt_nuevo.setEnabled(not si)
        self.zona_progreso.setVisible(si)
        self.pie.setVisible(not si)
        self.b_cancelar.setVisible(si)
        self.b_analizar.setEnabled(not si and bool(self.archivos))
        self.zona.setEnabled(not si)
        self.b_generar.setEnabled(not si)
        self.lbl_progreso.setText(texto)
        self.lbl_progreso_rev.setText(texto if si else "")
        self.barra_progreso.setValue(0)

    def _lanzar(self, funcion, al_terminar):
        hilo = QThread(self)
        trab = Trabajador(funcion)
        trab.moveToThread(hilo)
        hilo.started.connect(trab.ejecutar)
        trab.progreso.connect(self._al_progreso)
        self._al_terminar = al_terminar
        trab.terminado.connect(self._entregar_resultado, Qt.QueuedConnection)
        trab.fallo.connect(self._al_fallo)
        trab.terminado.connect(hilo.quit)
        trab.fallo.connect(hilo.quit)
        hilo.finished.connect(trab.deleteLater)
        hilo.finished.connect(hilo.deleteLater)
        self._hilo, self._trabajador = hilo, trab
        hilo.start()

    def _entregar_resultado(self, resultado):
        # Incluso las funciones locales de revisión se ejecutan en el hilo de la ventana.
        terminar = self._al_terminar
        self._al_terminar = None
        terminar(resultado)

    def _al_progreso(self, f: float, msg: str):
        self.barra_progreso.setValue(int(max(0.0, min(1.0, f)) * 1000))
        self.lbl_progreso.setText(msg)
        self.lbl_progreso_rev.setText(msg)

    def _al_fallo(self, msg: str):
        self._ocupado(False)
        _caja(self, "No se ha podido completar", msg, QMessageBox.Warning).exec()

    def _cancelar(self):
        if self._trabajador:
            self._trabajador.cancelar = True
            self.lbl_progreso.setText("Cancelando…")

    def analizar(self):
        if self._en_curso or not self.archivos:
            return
        self._guardar_ajustes()
        archivos = list(self.archivos)
        opciones = self._opciones()
        self._ocupado(True, "Preparando…")
        ajustes_detector = self._configuracion()

        def tarea(t: Trabajador):
            t.progreso.emit(0.0, "Cargando el modelo de lenguaje…")
            det = Detector(*ajustes_detector)
            docs, errores = [], []
            n = len(archivos)
            for i, ruta in enumerate(archivos):
                if t.cancelar:
                    raise D.Cancelado()

                def prog(f, m, i=i, ruta=ruta):
                    pref = f"{os.path.basename(ruta)}: " if n > 1 else ""
                    t.progreso.emit((i + f) / n, pref + m)
                try:
                    docs.append(D.analizar(ruta, det, opciones, prog, lambda: t.cancelar))
                except D.Cancelado:
                    raise
                except Exception as e:  # noqa: BLE001
                    traceback.print_exc()
                    errores.append((os.path.basename(ruta), str(e) or e.__class__.__name__))
            return docs, errores, det

        self._lanzar(tarea, self._analisis_terminado)

    def _analisis_terminado(self, resultado):
        self._ocupado(False)
        if resultado is None:
            return
        self.documentos, self.errores, self._ultimo_detector = resultado
        if not self.documentos:
            _caja(self, "No se ha podido analizar",
                  "\n".join(f"{n}: {e}" for n, e in self.errores), QMessageBox.Warning).exec()
            return
        if (self.chk_revisar.isChecked() or self._ultimo_detector.categorias & {"firma", "sensible", "cara"}
                or any(a for d in self.documentos for a in d.avisos if "procesadas con" not in a)):
            self._rellenar_revision()
            self.pila.setCurrentIndex(1)
        else:
            self.generar()

    # ------------------------------------------------------------ revisión
    def _rellenar_revision(self):
        self.arbol.blockSignals(True)
        self.arbol.clear()
        self._ubicaciones = {}
        total = 0
        for doc in self.documentos:
            padre = QTreeWidgetItem(self.arbol, [doc.nombre, ""])
            padre.setToolTip(0, doc.ruta)
            padre.setFlags(padre.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsAutoTristate)
            grupos = {}
            n = 0
            for pag, grupo in zip(doc.paginas, doc.hallazgos):
                for h in grupo:
                    clave = (doc.ruta, *h.clave)
                    grupos.setdefault(clave, []).append((doc, pag, h))
                    n += 1
            total += n
            padre.setText(1, str(n))
            for clave, casos in grupos.items():
                h = casos[0][2]
                texto = " ".join(h.texto.split())
                hijo = QTreeWidgetItem(padre, [f"{CATEGORIAS[h.categoria][0]}   ·   {texto}", str(len(casos))])
                hijo.setFlags(hijo.flags() | Qt.ItemIsUserCheckable)
                hijo.setCheckState(0, Qt.Unchecked if h.categoria in {"firma", "sensible"} else Qt.Checked)
                hijo.setData(0, Qt.UserRole, clave)
                self._ubicaciones[clave] = casos
            padre.setExpanded(True)
        self.contexto.setText("Selecciona un dato para ver el contexto. Doble clic para ampliar.")
        self._filtrar(self.filtro.text())
        self.arbol.blockSignals(False)
        ndocs = len(self.documentos)
        if total:
            self.lbl_resumen.setText(f"{total} datos personales en {ndocs} documento{'s' if ndocs != 1 else ''}. "
                                     "Desmarca lo que quieras conservar visible.")
        else:
            self.lbl_resumen.setText("No se han encontrado datos personales. Puedes añadir textos a mano abajo.")
        avisos = [f"{d.nombre}: {a}" for d in self.documentos for a in d.avisos if "procesadas con" not in a]
        avisos += [f"{n}: {e}" for n, e in self.errores]
        if self._ultimo_detector.categorias & {"sensible", "firma"}:
            avisos.insert(0, "Las sugerencias sobre salud, afiliación, firmas y sellos empiezan sin marcar. Marca las que quieras ocultar.")
        self._avisar(self.avisos_revision, avisos)
        self.avisos_revision.setVisible(bool(avisos))

    @staticmethod
    def _avisar(etiqueta, avisos):
        etiqueta.setTextFormat(Qt.PlainText)
        etiqueta.setToolTip("\n".join(avisos))
        resumen = avisos[:2]
        if len(avisos) > 2:
            resumen.append(f"Otros {len(avisos)-2} avisos. Deja el cursor aquí para leerlos.")
        etiqueta.setText("\n".join(resumen))

    def _filtrar(self, texto):
        for i in range(self.arbol.topLevelItemCount()):
            padre = self.arbol.topLevelItem(i)
            visible = False
            for j in range(padre.childCount()):
                hijo = padre.child(j)
                coincide = texto.casefold() in (padre.text(0)+" "+hijo.text(0)).casefold()
                hijo.setHidden(not coincide)
                visible |= coincide
            padre.setHidden(bool(texto) and not visible)

    @staticmethod
    def _fragmento(p, h):
        if h.inicio < 0:
            return h.texto
        return " ".join(p.texto[max(0, h.inicio-60):h.fin+60].split())

    def _contexto(self, item, anterior):
        casos = self._ubicaciones.get(item.data(0, Qt.UserRole)) if item else None
        self.contexto.setText(self._fragmento(*casos[0][1:]) if casos else "")

    def _previsualizar(self, item, columna):
        casos = self._ubicaciones.get(item.data(0, Qt.UserRole))
        if not casos:
            return
        dialogo = QDialog(self)
        dialogo.setWindowTitle("Vista previa del original")
        dialogo.resize(760, 680)
        lay = QVBoxLayout(dialogo)
        visor = QScrollArea()
        etiqueta = QLabel()
        etiqueta.setTextFormat(Qt.PlainText)
        visor.setWidget(etiqueta)
        lay.addWidget(visor)
        siguiente = QPushButton("Siguiente coincidencia")
        lay.addWidget(siguiente)
        indice = 0

        def mostrar():
            nonlocal indice
            doc, p, h = casos[indice]
            dialogo.setWindowTitle(f"{doc.nombre} ({indice+1} de {len(casos)})")
            try:
                datos = D.vista_previa(doc, p, h)
                if datos:
                    pix = QPixmap()
                    pix.loadFromData(datos)
                    etiqueta.setPixmap(pix)
                else:
                    etiqueta.setText(self._fragmento(p, h))
            except Exception:
                etiqueta.setText("No se pudo cargar la vista previa.")
            etiqueta.adjustSize()
            indice = (indice+1) % len(casos)
        siguiente.setVisible(len(casos)>1)
        siguiente.clicked.connect(mostrar)
        mostrar()
        dialogo.exec()

    def _excluidos(self) -> Set[Tuple[str, str]]:
        excl = set()
        for i in range(self.arbol.topLevelItemCount()):
            padre = self.arbol.topLevelItem(i)
            for j in range(padre.childCount()):
                h = padre.child(j)
                if h.checkState(0) != Qt.Checked:
                    excl.add(h.data(0, Qt.UserRole))
        return excl

    def _anadir_termino(self):
        termino = self.txt_nuevo.text().strip()
        if self._en_curso or not termino:
            return
        self.txt_nuevo.clear()
        actuales = self.txt_ocultar.toPlainText().rstrip("\n")
        self.txt_ocultar.setPlainText((actuales + "\n" if actuales else "") + termino)
        excluidos = self._excluidos()
        anteriores = set(self._ubicaciones)
        docs = self.documentos
        config = self._configuracion()
        self._ocupado(True, "Actualizando…")

        def tarea(t):
            det = Detector(*config)
            for d in docs:
                d.reanalizar(det)
            return excluidos

        def fin(excl):
            self._ocupado(False)
            self._rellenar_revision()
            self._restaurar_excluidos(excl or set(), anteriores)
        self._lanzar(tarea, fin)

    def _restaurar_excluidos(self, excl, anteriores):
        self.arbol.blockSignals(True)
        for i in range(self.arbol.topLevelItemCount()):
            padre = self.arbol.topLevelItem(i)
            for j in range(padre.childCount()):
                h = padre.child(j)
                clave = h.data(0, Qt.UserRole)
                if clave in anteriores:
                    h.setCheckState(0, Qt.Unchecked if clave in excl else Qt.Checked)
        self.arbol.blockSignals(False)

    # ------------------------------------------------------------ generación
    def generar(self):
        if self._en_curso:
            return
        excluidos = self._excluidos() if self.pila.currentIndex() == 1 else set()
        docs = list(self.documentos)
        opciones = self._opciones()
        self._ocupado(True, "Generando…")

        def tarea(t: Trabajador):
            salidas, errores = [], []
            n = len(docs)
            for i, d in enumerate(docs):
                if t.cancelar:
                    errores.append(("Lote", "Generación detenida por el usuario."))
                    break
                try:
                    salidas.append((d, D.generar(d, excluidos, opciones,
                                                 lambda f, m, i=i: t.progreso.emit((i + f) / n, m))))
                except Exception as e:  # noqa: BLE001
                    traceback.print_exc()
                    errores.append((d.nombre, str(e) or e.__class__.__name__))
            return salidas, errores, excluidos

        self._lanzar(tarea, self._generacion_terminada)

    def _generacion_terminada(self, resultado):
        self._ocupado(False)
        if resultado is None:
            return
        salidas, errores, excluidos = resultado
        while self.lista_resultado.count():
            w = self.lista_resultado.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.salidas = [s for _, s in salidas]
        total = 0
        for d, s in salidas:
            n = sum(1 for pag in D.hallazgos_activos(d, excluidos) for _ in pag)
            total += n
            fila = QFrame()
            fila.setObjectName("archivo")
            fl = QHBoxLayout(fila)
            fl.setContentsMargins(12, 8, 8, 8)
            col = QVBoxLayout()
            col.setSpacing(1)
            nombre = QLabel(os.path.basename(s))
            nombre.setObjectName("archivoNombre")
            info = QLabel(f"{n} dato{'s' if n != 1 else ''} ocultado{'s' if n != 1 else ''}  ·  {os.path.dirname(s)}")
            info.setObjectName("archivoInfo")
            col.addWidget(nombre)
            col.addWidget(info)
            fl.addLayout(col, 1)
            abrir = QPushButton("Abrir")
            abrir.setObjectName("enlace")
            abrir.setCursor(Qt.PointingHandCursor)
            abrir.clicked.connect(lambda _=False, s=s: QDesktopServices.openUrl(QUrl.fromLocalFile(s)))
            fl.addWidget(abrir)
            mostrar = QPushButton("Mostrar")
            mostrar.clicked.connect(lambda _=False, s=s: self._mostrar_en_finder(s))
            fl.addWidget(mostrar)
            self.lista_resultado.addWidget(fila)
        n_ok = len(salidas)
        self.lbl_exito.setText("Listo" if n_ok else "No se ha generado ningún documento")
        self.lbl_exito_icono.setVisible(bool(n_ok))
        self.lbl_exito_sub.setText(f"{n_ok} documento{'s' if n_ok != 1 else ''} anonimizado{'s' if n_ok != 1 else ''}, "
                                   f"{total} dato{'s' if total != 1 else ''} ocultado{'s' if total != 1 else ''}. "
                                   "Los originales no se han modificado.")
        avisos = [f"{d.nombre}: {a}" for d, _ in salidas for a in d.avisos if "procesadas con" not in a]
        avisos += [f"{n}: {e}" for n, e in errores + self.errores]
        self._avisar(self.avisos_resultado, avisos)
        self.avisos_resultado.setVisible(bool(avisos))
        self.b_finder.setEnabled(bool(self.salidas))
        self.pila.setCurrentIndex(2)

    def _mostrar_en_finder(self, ruta=None):
        if not self.salidas:
            return
        destino = os.path.normpath(ruta or self.salidas[0])
        if sys.platform == "darwin":
            subprocess.run(["open", "-R", destino], check=False)
        elif sys.platform == "win32":
            subprocess.run(["explorer", "/select,", destino], check=False)
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(destino)))

    def _reiniciar(self):
        self.arbol.clear()
        self._ubicaciones = {}
        self.filtro.clear()
        self.archivos = []
        self.documentos = []
        self.errores = []
        self._actualizar_lista()
        self.pila.setCurrentIndex(0)


class Aplicacion(QApplication):
    """Recibe los archivos soltados sobre el icono del Dock o abiertos con «Abrir con»."""
    archivos_abiertos = Signal(list)

    def event(self, e):
        if e.type() == QEvent.FileOpen:
            ruta = e.file() or e.url().toLocalFile()
            if ruta:
                self.archivos_abiertos.emit([ruta])
            return True
        return super().event(e)


def ejecutar(medir_arranque: bool = False) -> int:
    app = QApplication.instance() or Aplicacion(sys.argv)
    app.setApplicationName("Anonimizador")
    app.setApplicationDisplayName("Anonimizador")
    app.setOrganizationName("Anonimizador")
    app.setWindowIcon(QIcon(os.path.join(RECURSOS, "icono.png")))
    app.setStyleSheet(_estilo())
    v = Ventana()
    if isinstance(app, Aplicacion):
        app.archivos_abiertos.connect(v.anadir_archivos)
    iniciales = [a for a in sys.argv[1:] if os.path.exists(a)]
    if iniciales:
        v.anadir_archivos(iniciales)
    v.show()
    v.raise_()
    if medir_arranque:
        # Medición del arranque: avisa en cuanto la ventana está en pantalla y termina
        def avisar():
            print("VENTANA", flush=True)
            archivo, t0 = os.environ.get("ANONIMIZADOR_ARRANQUE_ARCHIVO"), os.environ.get("ANONIMIZADOR_T0")
            if archivo and t0:
                try:
                    with open(archivo, "w", encoding="utf-8") as f:
                        f.write(f"ARRANQUE {time.time() - float(t0):.3f}")
                except (OSError, ValueError):
                    pass
            os._exit(0)
        QTimer.singleShot(0, avisar)
    else:
        QTimer.singleShot(0, v.preparar_en_segundo_plano)
    return app.exec()
