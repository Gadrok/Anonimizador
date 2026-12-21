# -*- mode: python ; coding: utf-8 -*-
# Compilación del Anonimizador con PyInstaller en modo carpeta (onedir), sin UPX.
# macOS: genera dist/Anonimizador.app   ·   Windows: genera dist/Anonimizador/Anonimizador.exe
#
#   pyinstaller --noconfirm --clean anonimizador.spec

import os
import re
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

RAIZ = os.path.abspath(SPECPATH)
APP = os.path.join(RAIZ, "app")

with open(os.path.join(APP, "anonimizador", "__init__.py"), encoding="utf-8") as f:
    VERSION = re.search(r'__version__ = "([^"]+)"', f.read()).group(1)

AUTORIA = "Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena"

datas = [(os.path.join(APP, "anonimizador", "recursos"), os.path.join("anonimizador", "recursos"))]
hiddenimports = []

# Modelo de lenguaje español y los registros de spaCy (se localizan mediante metadatos de paquete)
try:
    datas += collect_data_files("es_core_news_md")
    datas += copy_metadata("es_core_news_md")
    hiddenimports += ["es_core_news_md"]
    for paquete in ("spacy", "thinc", "spacy-legacy", "spacy-loggers", "catalogue", "confection", "srsly"):
        datas += copy_metadata(paquete)
    hiddenimports += collect_submodules("spacy_legacy") + collect_submodules("spacy_loggers")
except Exception as e:  # el modelo es opcional: sin él, los nombres se detectan con reglas
    print(f"AVISO: modelo de lenguaje no incluido ({e})")

if sys.platform == "darwin":
    hiddenimports += ["objc", "Foundation", "Vision", "Quartz"]
elif sys.platform == "win32":
    hiddenimports += collect_submodules("winrt")

# Módulos que la app no usa (reducen tamaño y tiempo de arranque)
EXCLUIR = [
    "tkinter", "_tkinter", "turtle", "turtledemo", "idlelib", "test", "unittest.mock", "pydoc_data",
    "lib2to3", "xmlrpc", "distutils", "setuptools", "pip", "IPython", "matplotlib", "pandas", "scipy",
    "torch", "tensorflow", "cupy", "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtSql",
    "PySide6.QtTest", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtPdf", "PySide6.QtSvg",
    "PySide6.QtConcurrent", "PySide6.QtDBus", "PySide6.QtXml", "PySide6.QtHelp", "PySide6.QtMultimedia",
    "PySide6.QtWebEngineCore", "PySide6.QtDesigner", "PySide6.QtUiTools",
]
if sys.platform != "win32":
    EXCLUIR += ["winrt", "pytesseract"] if sys.platform == "darwin" else ["winrt"]

a = Analysis(
    [os.path.join(APP, "main.py")],
    pathex=[APP],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=EXCLUIR,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

icono = os.path.join(APP, "anonimizador", "recursos",
                     "Anonimizador.icns" if sys.platform == "darwin" else "icono.ico")

ficha_windows = None
if sys.platform == "win32":
    # Ficha del .exe (botón derecho > Propiedades > Detalles) con los créditos del autor
    from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable,
                                                     VarFileInfo, VarStruct, VSVersionInfo)
    numeros = tuple((int(x) for x in (VERSION.split(".") + ["0", "0", "0", "0"])[:4]))
    ficha_windows = VSVersionInfo(
        ffi=FixedFileInfo(filevers=numeros, prodvers=numeros),
        kids=[
            StringFileInfo([StringTable("0C0A04B0", [   # español (España, internacional), Unicode
                StringStruct("CompanyName", "Ayuntamiento de Benalmádena"),
                StringStruct("FileDescription", "Anonimizador"),
                StringStruct("FileVersion", VERSION),
                StringStruct("InternalName", "Anonimizador"),
                StringStruct("LegalCopyright", f"Creado por {AUTORIA}"),
                StringStruct("OriginalFilename", "Anonimizador.exe"),
                StringStruct("ProductName", "Anonimizador"),
                StringStruct("ProductVersion", VERSION),
                StringStruct("Comments", "Oculta datos personales en PDF, escaneados, imágenes y Word, sin conexión."),
            ])]),
            VarFileInfo([VarStruct("Translation", [0x0C0A, 1200])]),
        ],
    )

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,          # modo carpeta (onedir): arranque rápido, sin descomprimir
    name="Anonimizador",
    debug=False,
    strip=False,
    upx=False,                      # sin UPX (más rápido y sin falsos positivos de antivirus)
    console=False,
    argv_emulation=False,
    icon=icono if os.path.exists(icono) else None,
    version=ficha_windows,
)

coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, upx_exclude=[], name="Anonimizador")

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Anonimizador.app",
        icon=icono,
        bundle_identifier="local.anonimizador",
        version=VERSION,
        info_plist={
            "CFBundleName": "Anonimizador",
            "CFBundleDisplayName": "Anonimizador",
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "CFBundleGetInfoString": f"Anonimizador {VERSION} · {AUTORIA}",
            "NSHumanReadableCopyright": f"Creado por {AUTORIA}",
            "LSMinimumSystemVersion": "14.0",
            "LSApplicationCategoryType": "public.app-category.productivity",
            "NSHighResolutionCapable": True,
            "NSRequiresAquaSystemAppearance": False,
            "NSDocumentsFolderUsageDescription": "Para leer los documentos que eliges y guardar la copia anonimizada.",
            "NSDownloadsFolderUsageDescription": "Para leer los documentos que eliges y guardar la copia anonimizada.",
            "NSDesktopFolderUsageDescription": "Para leer los documentos que eliges y guardar la copia anonimizada.",
            "NSRemovableVolumesUsageDescription": "Para leer documentos de memorias USB y guardar la copia anonimizada.",
            "NSNetworkVolumesUsageDescription": "Para leer documentos de unidades de red y guardar la copia anonimizada.",
            "CFBundleDocumentTypes": [{
                "CFBundleTypeName": "Documento",
                "CFBundleTypeRole": "Viewer",
                "LSHandlerRank": "Alternate",
                "LSItemContentTypes": ["com.adobe.pdf", "public.jpeg", "public.png", "public.tiff",
                                       "com.microsoft.bmp", "org.webmproject.webp",
                                       "org.openxmlformats.wordprocessingml.document", "org.openxmlformats.spreadsheetml.sheet",
                                       "org.oasis-open.opendocument.text", "public.plain-text"],
            }],
        },
    )
