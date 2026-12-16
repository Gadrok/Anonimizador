"""Comprobación rápida del funcionamiento (versiones, motor de OCR y una prueba real)."""

import platform
import sys
import time
import traceback

lazy from PIL import Image, ImageDraw, ImageFont

from . import AUTOR, ORGANISMO, __version__
lazy from . import ocr
lazy from .detector import Detector

_FRASE = "Solicitud de D. Juan García López con DNI 12345678Z"


def _fuente(tam: int):
    for nombre in ("arial.ttf", "Arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf",
                   "/Library/Fonts/Arial.ttf", "DejaVuSans.ttf",
                   "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(nombre, tam)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size=tam)
    except TypeError:
        return ImageFont.load_default()


def informe() -> str:
    lineas = [f"Anonimizador {__version__} · {AUTOR} · {ORGANISMO}",
              f"Sistema: {platform.platform()}",
              f"Python: {sys.version.split()[0]}"]
    for modulo in ("pymupdf", "PySide6", "PIL", "docx", "spacy"):
        try:
            m = __import__(modulo)
            lineas.append(f"{modulo}: {getattr(m, '__version__', getattr(m, 'VersionBind', 'ok'))}")
        except Exception:
            lineas.append(f"{modulo}: no instalado")
    motor = ocr.motor_disponible()
    lineas.append(f"Motor de OCR: {motor or 'NINGUNO'}")

    img = Image.new("RGB", (1700, 260), "white")
    ImageDraw.Draw(img).text((40, 90), _FRASE, fill="black", font=_fuente(48))
    try:
        t = time.time()
        resultado = ocr.reconocer(img)
        texto = " ".join(p.texto for linea in resultado for p in linea)
        lineas.append(f"Prueba de OCR ({time.time() - t:.1f} s): \"{texto}\"")
        hallados = Detector(usar_spacy=False).analizar_texto(texto)
        cats = sorted({h.categoria for h in hallados})
        ok = "dni" in cats and "nombre" in cats
        lineas.append(f"Datos detectados en la prueba: {', '.join(cats) or 'ninguno'}")
        lineas.append("RESULTADO: correcto" if ok else "RESULTADO: el OCR funciona pero la lectura no es perfecta")
    except Exception as e:  # noqa: BLE001
        lineas.append(f"Prueba de OCR: ERROR {e}")
        lineas.append(traceback.format_exc())
        lineas.append("RESULTADO: el OCR no funciona")
    return "\n".join(lineas)


if __name__ == "__main__":
    print(informe())
