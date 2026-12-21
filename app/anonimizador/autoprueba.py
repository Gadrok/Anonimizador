"""Autoprueba: comprueba que esta compilación da los mismos resultados que la versión de referencia.

Se ejecuta con  Anonimizador --autoprueba  (el instalador la lanza antes de instalar).

Reglas de comparación:
* Páginas con texto digital, Word y texto plano: los datos detectados y el texto final
  deben ser IDÉNTICOS a la referencia.
* Páginas leídas con OCR: el motor de OCR cambia según el equipo (Apple Vision en Mac,
  Tesseract en la referencia), así que no se exige el mismo texto, pero sí que no quede
  ningún dato personal recuperable en el documento final.
* En todos los casos: metadatos de autor, programa, título y descripción vacíos.
"""

import json
import os
import re
import sys
import tempfile
import time
import traceback
import unicodedata
import zipfile

from . import __version__

lazy from . import documentos as D
lazy from . import ocr
lazy from .detector import Detector

RECURSOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recursos", "autoprueba")
SECRETOS = ["José Antonio", "García López", "12345678Z", "600123456", "jose.garcia", "ES9121000418",
            "C/ Real", "X1234567L", "María del Carmen", "Ruiz de la Torre", "Lucía Fernández", "87654321X",
            "655443322", "Antonio Machado"]
MODOS_OCR = {"ocr", "ocr_img", "docx_img"}


def _norm(s):
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[\s.\-/]", "", s.lower())


def _residuo(texto):
    n = _norm(texto)
    return sorted(s for s in SECRETOS if _norm(s) in n)


def _texto_y_metadatos(ruta):
    ext = os.path.splitext(ruta)[1].lower()
    if ext == ".pdf":
        import pymupdf
        with pymupdf.open(ruta) as d:
            meta = " ".join(v for k, v in d.metadata.items() if v and k not in ("format", "encryption"))
            meta += " " + (d.get_xml_metadata() or "")
            return "\n".join(p.get_text() for p in d), len(d), meta
    if ext == ".docx":
        with zipfile.ZipFile(ruta) as z:
            nombres = z.namelist()
            xml = "".join(z.read(n).decode("utf-8", "ignore") for n in nombres if n.endswith((".xml", ".rels")))
            props = "".join(z.read(n).decode("utf-8", "ignore") for n in ("docProps/core.xml", "docProps/app.xml")
                            if n in nombres)
        # campos que identifican a personas u organizaciones (las fechas y la revisión no)
        campos = r"creator|lastModifiedBy|title|subject|description|keywords|category|Company|Manager"
        valores = " ".join(re.findall(rf"<(?:\w+:)?(?:{campos})>([^<]+)<", props))
        return xml, 1, valores
    with open(ruta, encoding="utf-8") as f:
        return f.read(), 1, ""


def ejecutar(salida=print) -> bool:
    inicio = time.perf_counter()
    with open(os.path.join(RECURSOS, "referencia.json"), encoding="utf-8") as f:
        ref = json.load(f)
    det = Detector()
    fallos = []
    salida(f"Autoprueba del Anonimizador {__version__} · Python {sys.version.split()[0]}")
    motor = ocr.motor_disponible()
    salida(f"Motor de OCR: {motor or 'NINGUNO'} · modelo de lenguaje: {'sí' if det.usa_spacy else 'no'}")
    if motor == "OCR de Windows":
        idioma = ocr.idioma_ocr_windows()
        salida(f"Idioma del OCR de Windows: {idioma or 'desconocido'}"
               + ("" if idioma.lower().startswith("es") else " (sin el paquete de OCR en español)"))
    if not motor:
        salida("OCR: no disponible (se omiten los documentos escaneados; la app avisará al usarlos)")
    if ref.get("spacy") and not det.usa_spacy:
        fallos.append("falta el modelo de lenguaje es_core_news_md")
    with tempfile.TemporaryDirectory(prefix="anonimizador-autoprueba-") as tmp:
        for nombre, esperado in sorted(ref["documentos"].items()):
            if not motor and any(m in MODOS_OCR for m in esperado["modos"]):
                salida(f"  [-- ] {nombre}: omitido (necesita OCR)")
                continue
            try:
                op = D.Opciones(carpeta_salida=tmp)
                doc = D.analizar(os.path.join(RECURSOS, nombre), det, op)
                modos = [p.modo for p in doc.paginas]
                obtenidos = [[i, h.categoria, " ".join(h.texto.split())] for i, pag in enumerate(doc.hallazgos) for h in pag]
                out = D.generar(doc, set(), op)
                texto, paginas, meta = _texto_y_metadatos(out)
                problemas = []
                if modos != esperado["modos"]:
                    problemas.append(f"tipo de páginas {modos} en vez de {esperado['modos']}")
                digitales = {i for i, m in enumerate(esperado["modos"]) if m not in MODOS_OCR}
                a = [h for h in esperado["hallazgos"] if h[0] in digitales]
                b = [h for h in obtenidos if h[0] in digitales]
                if a != b:
                    problemas.append(f"datos detectados distintos: faltan {[h[2] for h in a if h not in b]}, "
                                     f"sobran {[h[2] for h in b if h not in a]}")
                hay_ocr = any(m in MODOS_OCR for m in esperado["modos"])
                if not hay_ocr and esperado.get("texto_salida") is not None and " ".join(texto.split()) != esperado["texto_salida"]:
                    problemas.append("el texto del documento final no coincide con la referencia")
                if paginas != esperado["paginas_salida"]:
                    problemas.append(f"{paginas} páginas en vez de {esperado['paginas_salida']}")
                res = _residuo(texto)
                if res != esperado["residuo"]:
                    problemas.append(f"quedan datos recuperables: {res}")
                if (meta or "").strip():
                    problemas.append(f"el documento final conserva metadatos: {meta.strip()[:80]!r}")
                estado = "OK " if not problemas else "MAL"
                salida(f"  [{estado}] {nombre}: {len(obtenidos)} datos ocultados" + ("" if not problemas else " · " + "; ".join(problemas)))
                if problemas:
                    fallos.append(nombre)
            except Exception as e:  # noqa: BLE001
                fallos.append(nombre)
                salida(f"  [MAL] {nombre}: error {e}")
                salida(traceback.format_exc())
    salida(f"Resultado: {'CORRECTO' if not fallos else 'FALLOS en ' + ', '.join(fallos)} "
           f"({time.perf_counter() - inicio:.1f} s)")
    return not fallos
