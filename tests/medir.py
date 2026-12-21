"""Mediciones reproducibles desde la raíz. Usar Python 3.15.2 y el mismo OCR en las dos versiones."""
import argparse
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

import pymupdf as fitz


def medir(raiz, paginas, blancos):
    app = raiz/"app"
    fixtures = raiz/"tests"/"fixtures"
    sys.path.insert(0, str(app))
    tiempos = []
    for _ in range(3):
        inicio = time.perf_counter()
        subprocess.run([sys.executable, str(app/"main.py"), "--medir-arranque"],
                       env=dict(os.environ, QT_QPA_PLATFORM="offscreen"), check=True, stdout=subprocess.DEVNULL)
        tiempos.append(time.perf_counter()-inicio)
    print(f"Ventana (mediana de tres) {statistics.median(tiempos):.3f} s")
    from anonimizador import documentos as d, ocr
    from anonimizador.detector import Detector
    inicio = time.perf_counter()
    detector = Detector()
    print(f"Detector con spaCy={detector.usa_spacy} en {time.perf_counter()-inicio:.2f} s")
    with tempfile.TemporaryDirectory() as tmp:
        op = d.Opciones(carpeta_salida=tmp)
        inicio = time.perf_counter()
        for _ in range(13):
            for nombre in ("digital.pdf", "escrito.docx", "nota.txt", "word.pdf"):
                doc = d.analizar(str(fixtures/nombre), detector, op)
                d.generar(doc, set(), op)
        print(f"Lote de 52 documentos {time.perf_counter()-inicio:.2f} s")
        ruta = str(Path(tmp)/"escaneado.pdf")
        with fitz.open(fixtures/"escaneado.pdf") as origen, fitz.open() as pdf:
            for _ in range(paginas-blancos):
                pdf.insert_pdf(origen)
            blanco = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 2480, 3508), False)
            blanco.clear_with(255)
            for _ in range(blancos):
                p = pdf.new_page()
                p.insert_image(p.rect, pixmap=blanco)
            pdf.save(ruta, garbage=4, deflate=True)
        reconocer = ocr.reconocer
        llamadas = 0

        def contar(imagen):
            nonlocal llamadas
            llamadas += 1
            return reconocer(imagen)

        ocr.reconocer = contar
        try:
            a = time.perf_counter()
            doc = d.analizar(ruta, detector, op)
            b = time.perf_counter()
            resultado = d.generar(doc, set(), op)
            c = time.perf_counter()
        finally:
            ocr.reconocer = reconocer
        with fitz.open(resultado) as pdf:
            assert len(pdf) == paginas
        print(f"{paginas} páginas ({blancos} en blanco), {llamadas} llamadas OCR, "
              f"análisis {b-a:.2f} s, generación {c-b:.2f} s, total {c-a:.2f} s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--raiz", type=Path, default=Path.cwd())
    parser.add_argument("--paginas", type=int, default=14)
    parser.add_argument("--blancos", type=int, default=4)
    args = parser.parse_args()
    medir(args.raiz, args.paginas, args.blancos)
