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


def _foto(f):
    from PIL import Image
    with Image.open(f) as im:
        im.load()
        _exigir(not im.getexif().get(315) and not im.getexif().get(34853)
                and not any(k in im.info for k in ("xmp", "exif", "comment", "icc_profile")))


def _contenido(ruta, tipo, paginas):
    if ruta.lower().endswith(".pdf"):
        import pymupdf as fitz
        with fitz.open(ruta) as pdf:
            _exigir(len(pdf) == paginas and not pdf.get_ocgs() and not pdf.embfile_count()
                    and not pdf.get_xml_metadata() and not pdf.get_toc())
            _exigir(not any(v for k, v in pdf.metadata.items() if k not in ("format", "encryption")))
            for p in pdf:
                _exigir(not p.get_links() and not list(p.annots()) and not list(p.widgets()))
                yield p.get_text(clip=fitz.INFINITE_RECT())
    elif tipo == "imagen":
        _foto(ruta)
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
                    _foto(io.BytesIO(z.read(n)))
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
    for contenido in _contenido(ruta, doc.tipo, doc.num_paginas):
        normal = _normalizar(contenido)
        for secreto in secretos:
            if len(secreto) >= 4:
                _exigir(secreto not in normal)
            elif secreto:
                _exigir(not re.search(r"(?<!\w)" + re.escape(secreto) + r"(?!\w)", contenido.casefold()))
