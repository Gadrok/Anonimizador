"""Lectura real con Tesseract que usan los dos simuladores (devuelve palabras y líneas con cajas)."""
import os, threading
import pytesseract
from PIL import Image
CONTADOR = {"llamadas": 0, "max_lado": 0, "hilos": set()}
def leer(img):
    CONTADOR["llamadas"] += 1
    CONTADOR["max_lado"] = max(CONTADOR["max_lado"], max(img.size))
    CONTADOR["hilos"].add(threading.current_thread().name)
    d = pytesseract.image_to_data(img.convert("RGB"), lang="spa+eng", output_type=pytesseract.Output.DICT)
    lineas = {}
    orden = []
    for i, t in enumerate(d["text"]):
        t = (t or "").strip()
        if not t:
            continue
        k = (d["block_num"][i], d["par_num"][i], d["line_num"][i])
        if k not in lineas:
            lineas[k] = []; orden.append(k)
        lineas[k].append((t, d["left"][i], d["top"][i], d["width"][i], d["height"][i]))
    return [lineas[k] for k in orden]
