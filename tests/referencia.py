"""Calcula el resultado observable de la app para cada documento de prueba.

Se usa para comparar versiones: mismo resultado = mismos datos detectados, mismo
texto final y ningún rastro recuperable de los datos personales.

Uso: python referencia.py <carpeta app> <carpeta fixtures> <salida.json>
"""
import json
import os
import re
import sys
import tempfile
import unicodedata
import zipfile

SECRETOS = ["José Antonio", "García López", "12345678Z", "600123456", "jose.garcia", "ES9121000418",
            "C/ Real", "X1234567L", "María del Carmen", "Ruiz de la Torre", "Lucía Fernández", "87654321X",
            "655443322", "Antonio Machado"]
OCR = {"escaneado.pdf", "escaneado_con_capa.pdf", "foto.jpg", "foto_exif.jpg", "mixto_dni.pdf"}


def norm(s):
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[\s.\-/]", "", s.lower())


def texto_salida(ruta):
    ext = os.path.splitext(ruta)[1].lower()
    if ext == ".pdf":
        import pymupdf
        with pymupdf.open(ruta) as d:
            return "\n".join(p.get_text() for p in d), len(d)
    if ext == ".docx":
        with zipfile.ZipFile(ruta) as z:
            xml = "".join(z.read(n).decode("utf-8", "ignore") for n in z.namelist() if n.endswith((".xml", ".rels")))
        return xml, 1
    if ext in (".txt", ".md", ".csv"):
        with open(ruta, encoding="utf-8") as f:
            return f.read(), 1
    return "", 1


def residuo(texto):
    n = norm(texto)
    return sorted(s for s in SECRETOS if norm(s) in n)


def calcular(app, fixtures):
    sys.path.insert(0, app)
    from anonimizador import documentos as D
    from anonimizador.detector import Detector
    det = Detector()
    salida = {"spacy": det.usa_spacy, "documentos": {}}
    tmp = tempfile.mkdtemp()
    for nombre in sorted(os.listdir(fixtures)):
        ruta = os.path.join(fixtures, nombre)
        if not D.tipo_de(ruta):
            continue
        op = D.Opciones(carpeta_salida=tmp)
        doc = D.analizar(ruta, det, op)
        hallazgos = [[i, h.categoria, " ".join(h.texto.split())] for i, pag in enumerate(doc.hallazgos) for h in pag]
        out = D.generar(doc, set(), op)
        texto, paginas = texto_salida(out)
        salida["documentos"][nombre] = {
            "ocr": nombre in OCR,
            "modos": [p.modo for p in doc.paginas],
            "hallazgos": hallazgos,
            "categorias": sorted({h[1] for h in hallazgos}),
            "texto_salida": " ".join(texto.split()) if os.path.splitext(out)[1] in (".txt", ".pdf") else None,
            "paginas_salida": paginas,
            "residuo": residuo(texto),
        }
    return salida


if __name__ == "__main__":
    res = calcular(sys.argv[1], sys.argv[2])
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(f"{len(res['documentos'])} documentos; spaCy={res['spacy']}")
