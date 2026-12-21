"""Verificación local de la copia cerrada antes de hacerla visible."""
import hashlib
import io
import re
import unicodedata
import zipfile


def huella(ruta):
    with open(ruta, "rb") as f:
        return hashlib.file_digest(f, "sha256").digest()


def _normalizar(texto):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFD", texto.casefold()))


def _exigir(condicion):
    if not condicion:
        raise ValueError("Se ha bloqueado la copia por contenido o metadatos residuales.")


def _comprobar_zonas(imagen, pagina, grupo):
    """Verificar el interior de las cajas tras decodificar la imagen de salida."""
    from .documentos import _rects_de
    giro = pagina.extra.get("giro", 0)
    if giro:
        imagen = imagen.rotate(giro, expand=True)
    for x, y, a, b in _rects_de(pagina, grupo, 0):
        # Excluir el borde, donde JPEG puede introducir ruido de compresión.
        dx, dy = (a-x)*0.15, (b-y)*0.15
        caja = (max(0, int(x+dx)), max(0, int(y+dy)), min(imagen.width, int(a-dx)), min(imagen.height, int(b-dy)))
        if caja[0] < caja[2] and caja[1] < caja[3]:
            interior = imagen.crop(caja).convert("L")
            _exigir(interior.getextrema()[1] < 96)


def _foto(f, zonas=()):
    from PIL import Image
    with Image.open(f) as im:
        im.load()
        for p, grupo in zonas:
            _comprobar_zonas(im, p, grupo)
        _exigir(not im.getexif().get(315) and not im.getexif().get(34853)
                and not any(k in im.info for k in ("xmp", "exif", "comment", "icc_profile")))


def _contenido(ruta, doc, activos):
    tipo, paginas = doc.tipo, doc.num_paginas
    zonas = {}
    for p, grupo in zip(doc.paginas, activos):
        if grupo and p.modo in ("ocr", "ocr_img", "docx_img"):
            zonas.setdefault(p.extra.get("parte", p.indice), []).append((p, grupo))
    if ruta.lower().endswith(".pdf"):
        import pymupdf as fitz
        with fitz.open(ruta) as pdf:
            _exigir(len(pdf) == paginas and not pdf.get_ocgs() and not pdf.embfile_count()
                    and not pdf.get_xml_metadata() and not pdf.get_toc())
            _exigir(not any(v for k, v in pdf.metadata.items() if k not in ("format", "encryption")))
            for p in pdf:
                _exigir(not p.get_links() and not list(p.annots()) and not list(p.widgets()))
                if p.number in zonas:
                    fotos = p.get_images()
                    _exigir(len(fotos) == 1)
                    datos = pdf.extract_image(fotos[0][0])
                    _foto(io.BytesIO(datos["image"]), zonas[p.number])
                yield p.get_text(clip=fitz.INFINITE_RECT())
    elif tipo == "imagen":
        _foto(ruta, zonas.get(0, ()))
    elif tipo == "plano":
        with open(ruta, encoding="utf-8") as f:
            yield f.read()
    else:
        from lxml import etree
        with zipfile.ZipFile(ruta) as z:
            _exigir(z.testzip() is None)
            for n in z.namelist():
                _exigir(not n.startswith(("docProps/", "customXml/", "word/embeddings/", "xl/externalLinks/")))
                if n.startswith("word/media/"):
                    _foto(io.BytesIO(z.read(n)), zonas.get("/"+n, ()))
                if n.endswith((".xml", ".rels")):
                    raiz = etree.fromstring(z.read(n), etree.XMLParser(resolve_entities=False, no_network=True))
                    _exigir(not raiz.xpath('//*[@TargetMode="External"]'))
                    yield "".join(raiz.itertext())
                    if not n.endswith(("/styles.xml", "/stylesWithEffects.xml")):
                        yield "\n".join(v for e in raiz.iter() for v in e.attrib.values())
                    else:
                        yield "\n".join(raiz.xpath('//*[local-name()="name"]/@*'))


def comprobar(ruta, doc, activos):
    # Las palabras repartidas entre runs o líneas deben seguir siendo reconocibles.
    secretos = {_normalizar(h.texto) for grupo in activos for h in grupo if h.inicio >= 0}
    for contenido in _contenido(ruta, doc, activos):
        normal = _normalizar(contenido)
        for secreto in secretos:
            if len(secreto) >= 4:
                _exigir(secreto not in normal)
            elif secreto:
                _exigir(not re.search(r"(?<!\w)" + re.escape(secreto) + r"(?!\w)", contenido.casefold()))
