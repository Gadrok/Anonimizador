"""Lectura, análisis y generación de documentos anonimizados.

Formatos admitidos: PDF (digital o escaneado), imágenes (JPG, PNG, TIFF, BMP),
Word (.docx) y texto plano (.txt, .md, .csv).

* PDF digital: el texto se elimina de verdad (no solo se tapa) y se dibuja un
  recuadro negro. Las imágenes incrustadas grandes se pasan por OCR y se
  borran los píxeles afectados.
* PDF escaneado e imágenes: OCR local, tachado sobre la imagen y
  reconstrucción de la página (opcionalmente con capa de texto buscable).
* Word y texto: sustitución por marcadores ([NOMBRE], [DNI]...).

En todos los casos se eliminan los metadatos del archivo resultante."""

import io
import os
import re
import tempfile
from . import verificacion
from dataclasses import dataclass, field, replace
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

# Importaciones diferidas (Python 3.15, PEP 810): cada librería se carga la primera vez que se usa.
lazy from PIL import Image, ImageDraw, ImageOps, ImageChops
lazy import pymupdf as fitz

lazy from . import ocr, visuales
from .categorias import CATEGORIAS
lazy from .detector import RE_EMAIL, Detector, Hallazgo

EXT_PDF = {".pdf"}
EXT_IMAGEN = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp"}
EXT_DOCX = {".docx"}
EXT_TEXTO = {".txt", ".md", ".csv"}
EXTENSIONES = {".xlsx", ".odt"} | EXT_PDF | EXT_IMAGEN | EXT_DOCX | EXT_TEXTO

Rect = Tuple[float, float, float, float]
Progreso = Callable[[float, str], None]


class Cancelado(Exception):
    pass


@dataclass
class Opciones:
    renombrar: bool = False
    forzar_ocr: bool = False
    pdf_buscable: bool = True
    ocr_imagenes_incrustadas: bool = True
    dpi: int = 300
    carpeta_salida: Optional[str] = None


@dataclass
class Unidad:
    ini: int
    fin: int
    rect: Rect


@dataclass
class Pagina:
    indice: int              # página del PDF / fotograma / parte del docx
    modo: str                # "texto" | "ocr" | "ocr_img" | "docx" | "plano"
    texto: str
    unidades: List[Unidad] = field(default_factory=list)
    dpi: int = 300
    extra: dict = field(default_factory=dict)


@dataclass
class Documento:
    ruta: str
    tipo: str
    paginas: List[Pagina]
    hallazgos: List[List[Hallazgo]] = field(default_factory=list)
    avisos: List[str] = field(default_factory=list)
    num_paginas: int = 0
    huella: bytes = b""

    @property
    def nombre(self) -> str:
        return os.path.basename(self.ruta)

    def reanalizar(self, detector: Detector) -> None:
        self.hallazgos = detector.analizar([p.texto for p in self.paginas])
        for p, grupo in zip(self.paginas, self.hallazgos):
            grupo.extend(p.extra.get("visuales", []))


def tipo_de(ruta: str) -> Optional[str]:
    ext = os.path.splitext(ruta)[1].lower()
    if ext in (".xlsx", ".odt"):
        return ext[1:]
    if ext in EXT_PDF:
        return "pdf"
    if ext in EXT_IMAGEN:
        return "imagen"
    if ext in EXT_DOCX:
        return "docx"
    if ext in EXT_TEXTO:
        return "plano"
    return None


# ====================================================================== análisis

def analizar(ruta: str, detector: Detector, opciones: Opciones,
             progreso: Optional[Progreso] = None,
             cancelado: Optional[Callable[[], bool]] = None) -> Documento:
    progreso = progreso or (lambda f, m: None)
    cancelado = cancelado or (lambda: False)
    digest = verificacion.huella(ruta)
    tipo = tipo_de(ruta)
    if tipo == "pdf":
        doc = _analizar_pdf(ruta, opciones, progreso, cancelado, detector.categorias)
    elif tipo == "imagen":
        doc = _analizar_imagen(ruta, opciones, progreso, cancelado, detector.categorias)
    elif tipo == "docx":
        doc = _analizar_docx(ruta, progreso, cancelado, detector.categorias)
    elif tipo in ("xlsx", "odt"):
        from . import oficina
        doc = oficina.analizar(ruta, tipo, cancelado)
    elif tipo == "plano":
        doc = _analizar_plano(ruta)
    else:
        raise ValueError("Formato no admitido")
    progreso(0.97, "Buscando datos personales")
    doc.huella = digest
    if "nombre" in detector.categorias and not detector.usa_spacy:
        doc.avisos.append("Modelo de lenguaje no disponible. Revisa los nombres manualmente.")
    doc.reanalizar(detector)
    if tipo in ("pdf", "imagen") and not any(p.texto.strip() for p in doc.paginas):
        doc.avisos.append("No se ha podido leer texto en el documento.")
    return doc


def _texto_desde_lineas(lineas: List[ocr.Linea], escala: float = 1.0,
                        filtro: Optional[Callable[[ocr.PalabraOCR], bool]] = None) -> Tuple[str, List[Unidad]]:
    partes: List[str] = []
    unidades: List[Unidad] = []
    pos = 0
    y_ant = None
    alto_ant = None
    for linea in lineas:
        palabras = [p for p in linea if filtro is None or filtro(p)]
        if not palabras:
            continue
        y0 = min(p.y0 for p in palabras)
        alto = max(p.y1 for p in palabras) - y0
        if partes:
            sep = "\n"
            if y_ant is not None and alto_ant and (y0 - y_ant) > 1.8 * max(alto, alto_ant):
                sep = "\n\n"
            partes.append(sep)
            pos += len(sep)
        for i, p in enumerate(palabras):
            if i:
                partes.append(" ")
                pos += 1
            partes.append(p.texto)
            unidades.append(Unidad(pos, pos + len(p.texto),
                                   (p.x0 * escala, p.y0 * escala, p.x1 * escala, p.y1 * escala)))
            pos += len(p.texto)
        y_ant, alto_ant = max(p.y1 for p in palabras), alto
    return "".join(partes), unidades


def _puntuacion(lineas: List[ocr.Linea]) -> Tuple[int, float]:
    palabras = [p.texto for l in lineas for p in l]
    buenas = sum(1 for w in palabras if len(w) >= 3 and re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+[.,:;]?", w)
                 and re.search(r"[aeiouáéíóúAEIOUÁÉÍÓÚ]", w))
    return buenas, buenas / max(1, len(palabras))


def _ocr_orientado(img: Image.Image) -> Tuple[List[ocr.Linea], int]:
    """OCR probando giros de 90/180/270 grados si el texto leído no parece correcto."""
    if all(a == b for a, b in img.getextrema()):
        return [], 0
    lineas = ocr.reconocer(img)
    buenas, ratio = _puntuacion(lineas)
    if buenas >= 25 and ratio >= 0.45:
        return lineas, 0
    mejor = (buenas, lineas, 0)
    for giro in (90, 270, 180):
        cand = ocr.reconocer(img.rotate(giro, expand=True))
        b, _ = _puntuacion(cand)
        if b > mejor[0] * 1.5 and b >= 8:
            mejor = (b, cand, giro)
    return mejor[1], mejor[2]


def _abrir_pdf(ruta: str):
    pdf = fitz.open(ruta)
    if pdf.needs_pass:
        pdf.close()
        raise ValueError("El PDF está protegido con contraseña. Ábrelo y guárdalo sin protección primero.")
    if hasattr(pdf, "bake"):
        try:
            # incorpora al contenido los formularios rellenos y las anotaciones visibles
            pdf.bake(annots=True, widgets=True)
        except Exception:
            pdf.close()
            raise
    return pdf


def _cobertura_imagenes(pagina) -> Tuple[float, List[Rect]]:
    area = abs(pagina.rect) or 1.0
    rects = []
    total = 0.0
    try:
        for info in pagina.get_image_info():
            r = fitz.Rect(info["bbox"]) & (pagina.rect * pagina.derotation_matrix)
            if r.is_empty:
                continue
            rects.append(tuple(r))
            total += abs(r)
    except Exception as exc:
        raise ValueError("No se pudieron analizar las imágenes del PDF.") from exc
    return min(1.0, total / area), rects


def _texto_invisible(pagina) -> float:
    try:
        trazas = pagina.get_texttrace()
        if not trazas:
            return 0.0
        invis = sum(len(t["chars"]) for t in trazas if t.get("type") == 3 or t.get("opacity", 1) == 0)
        total = sum(len(t["chars"]) for t in trazas) or 1
        return invis / total
    except Exception as exc:
        raise ValueError("No se pudo analizar la capa de texto.") from exc


def _texto_digital(pagina) -> Tuple[str, List[Unidad]]:
    partes: List[str] = []
    unidades: List[Unidad] = []
    pos = 0
    datos = pagina.get_text("rawdict")
    primer_bloque = True
    for bloque in datos.get("blocks", []):
        if bloque.get("type") != 0:
            continue
        if not primer_bloque:
            partes.append("\n\n")
            pos += 2
        primer_bloque = False
        primera_linea = True
        for linea in bloque.get("lines", []):
            if not primera_linea:
                partes.append("\n")
                pos += 1
            primera_linea = False
            for span in linea.get("spans", []):
                tam = float(span.get("size") or 10)
                horizontal = abs(linea.get("dir", (1, 0))[1]) < 0.1
                for ch in span.get("chars", []):
                    c = ch.get("c", "")
                    if not c:
                        continue
                    if c in "\n\r":
                        c = " "
                    partes.append(c)
                    x0, y0, x1, y1 = ch["bbox"]
                    if horizontal:
                        # caja ajustada al cuerpo del texto para no invadir las líneas vecinas
                        oy = ch["origin"][1]
                        y0, y1 = max(y0, oy - 0.78 * tam), min(y1, oy + 0.22 * tam)
                    unidades.append(Unidad(pos, pos + len(c), (x0, y0, x1, y1)))
                    pos += len(c)
    return "".join(partes), unidades


def _analizar_pdf(ruta, opciones: Opciones, progreso, cancelado, categorias) -> Documento:
    pdf = _abrir_pdf(ruta)
    paginas: List[Pagina] = []
    avisos: List[str] = []
    n = len(pdf)
    paginas_ocr = 0
    try:
        for i in range(n):
            if cancelado():
                raise Cancelado()
            pag = pdf[i]
            progreso(i / max(n, 1) * 0.95, f"Leyendo página {i + 1} de {n}")
            texto_crudo = pag.get_text("text").strip()
            cobertura, rects_img = _cobertura_imagenes(pag)
            escaneada = (
                opciones.forzar_ocr
                or (len(texto_crudo) < 40 and cobertura > 0.2)
                or (cobertura > 0.6 and (len(texto_crudo) < 200 or _texto_invisible(pag) > 0.5))
            )
            if escaneada:
                paginas_ocr += 1
                progreso(i / max(n, 1) * 0.95, f"Reconociendo texto (OCR) en la página {i + 1} de {n}")
                img = _renderizar(pag, opciones.dpi)
                lineas, giro = _ocr_orientado(img)
                texto, unidades = _texto_desde_lineas(lineas)
                paginas.append(Pagina(i, "ocr", texto, unidades, opciones.dpi,
                                      {"lineas": lineas, "tam": img.size, "giro": giro}))
                visuales.explorar(paginas[-1], img.rotate(giro, expand=True) if giro else img, categorias)
                continue

            texto, unidades = _texto_digital(pag)
            paginas.append(Pagina(i, "texto", texto, unidades))

            img = None
            if rects_img and opciones.ocr_imagenes_incrustadas:
                progreso(i / max(n, 1) * 0.95, f"Revisando imágenes de la página {i + 1} de {n}")
                img = _renderizar(pag, opciones.dpi)
                esc = opciones.dpi / 72.0
                # las cajas de imagen están en coordenadas sin rotar; se pasan a las del render
                mat = pag.rotation_matrix * fitz.Matrix(esc, esc)
                zonas = [fitz.Rect(r) * mat for r in rects_img]
                if cobertura < 0.08 and len(zonas) == 1:
                    # Un DNI pequeño pierde resolución si Windows reduce todo el folio.
                    r = zonas[0].irect
                    lineas = ocr.reconocer(img.crop(tuple(r)))
                    for linea in lineas:
                        for palabra in linea:
                            palabra.x0 += r.x0
                            palabra.x1 += r.x0
                            palabra.y0 += r.y0
                            palabra.y1 += r.y0
                else:
                    lineas = ocr.reconocer(img)

                def dentro(p, zonas=zonas):
                    cx, cy = (p.x0 + p.x1) / 2, (p.y0 + p.y1) / 2
                    return any(z.contains(fitz.Point(cx, cy)) for z in zonas)
                texto2, unidades2 = _texto_desde_lineas(lineas, filtro=dentro)
                if texto2.strip():
                    paginas.append(Pagina(i, "ocr_img", texto2, unidades2, opciones.dpi))
            if rects_img or pag.get_drawings() or "firma" in categorias:
                if img is None:
                    img = _renderizar(pag, opciones.dpi)
                # Trabajar en coordenadas del render incluso en PDF con /Rotate.
                mat = pag.rotation_matrix * fitz.Matrix(opciones.dpi/72, opciones.dpi/72)
                vista = Pagina(i, "ocr_img", texto, [Unidad(u.ini, u.fin, tuple(fitz.Rect(u.rect)*mat))
                                                     for u in unidades], opciones.dpi)
                visuales.explorar(vista, img, categorias)
                if vista.extra["visuales"]:
                    vista.texto = ""
                    vista.unidades = []
                    paginas.append(vista)
    finally:
        pdf.close()
    if paginas_ocr:
        motor = ocr.motor_disponible() or "OCR"
        avisos.append(f"{paginas_ocr} página(s) escaneada(s) procesadas con {motor}.")
    return Documento(ruta, "pdf", paginas, avisos=avisos, num_paginas=n)


def _renderizar(pagina, dpi: int) -> Image.Image:
    pix = pagina.get_pixmap(dpi=dpi, colorspace=fitz.csRGB, alpha=False)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def _fotogramas(ruta: str) -> List[Image.Image]:
    img = Image.open(ruta)
    marcos = []
    try:
        i = 0
        while True:
            img.seek(i)
            marcos.append(ImageOps.exif_transpose(img.copy()).convert("RGB"))
            i += 1
    except EOFError:
        pass
    return marcos or [ImageOps.exif_transpose(img).convert("RGB")]


def _pagina_imagen(img, indice, modo, categorias):
    factor = max(1.0, 1800 / max(img.size))
    ampliada = (img.resize((int(img.width*factor), int(img.height*factor)), Image.LANCZOS)
                if factor > 1 else img)
    lineas, giro = _ocr_orientado(ampliada)
    texto, unidades = _texto_desde_lineas(lineas, escala=1/factor)
    p = Pagina(indice, modo, texto, unidades, extra={"tam": img.size, "giro": giro})
    visuales.explorar(p, img.rotate(giro, expand=True) if giro else img, categorias)
    return p


def _analizar_imagen(ruta, opciones: Opciones, progreso, cancelado, categorias) -> Documento:
    marcos = _fotogramas(ruta)
    paginas = []
    for i, img in enumerate(marcos):
        if cancelado():
            raise Cancelado()
        progreso(i / len(marcos) * 0.95, f"Reconociendo texto (OCR) {i + 1} de {len(marcos)}")
        paginas.append(_pagina_imagen(img, i, "ocr", categorias))
    return Documento(ruta, "imagen", paginas, num_paginas=len(marcos))


# ---------------------------------------------------------------- docx

_TIPOS_WORD = (
    "wordprocessingml.document.main+xml", "wordprocessingml.header+xml", "wordprocessingml.footer+xml",
    "wordprocessingml.footnotes+xml", "wordprocessingml.endnotes+xml", "wordprocessingml.comments+xml",
    "wordprocessingml.template.main+xml",
)


def _partes_word(docx_doc):
    partes = []
    for parte in docx_doc.part.package.iter_parts():
        if any(parte.content_type.endswith(t) for t in _TIPOS_WORD):
            partes.append(parte)
    partes.sort(key=lambda p: str(p.partname))
    return partes


def _xml_de(parte):
    from lxml import etree
    if hasattr(parte, "_element"):
        return parte._element, False
    return etree.fromstring(parte.blob, etree.XMLParser(resolve_entities=False, no_network=True)), True


def _parrafos(raiz):
    """Por cada párrafo, lista de segmentos (elemento w:t o None, texto)."""
    from docx.oxml.ns import qn
    W_P, W_T, W_DT, W_TAB, W_BR = qn("w:p"), qn("w:t"), qn("w:delText"), qn("w:tab"), qn("w:br")
    resultado = []
    for p in raiz.iter(W_P):
        segmentos = []
        for el in p.iter(W_T, W_DT, W_TAB, W_BR):
            anc = next(el.iterancestors(W_P), None)
            if anc is not p:
                continue
            if el.tag in (W_T, W_DT):
                segmentos.append((el, el.text or ""))
            elif el.tag == W_TAB:
                segmentos.append((None, "\t"))
            else:
                segmentos.append((None, "\n"))
        resultado.append(segmentos)
    return resultado


_FORMATOS_IMG_WORD = {"image/png": "PNG", "image/jpeg": "JPEG", "image/jpg": "JPEG", "image/bmp": "BMP",
                      "image/tiff": "TIFF", "image/gif": "GIF", "image/webp": "WEBP"}


def _imagenes_word(docx_doc):
    """Imágenes del cuerpo del Word que se pueden leer y tachar (no miniaturas)."""
    res = []
    for parte in docx_doc.part.package.iter_parts():
        nombre = str(parte.partname)
        if parte.content_type in _FORMATOS_IMG_WORD and not nombre.startswith("/docProps"):
            res.append(parte)
    res.sort(key=lambda p: str(p.partname))
    return res


def _analizar_docx(ruta, progreso, cancelado, categorias) -> Documento:
    import docx
    progreso = progreso or (lambda f, m: None)
    cancelado = cancelado or (lambda: False)
    d = docx.Document(ruta)
    paginas = []
    for i, parte in enumerate(_partes_word(d)):
        raiz, _ = _xml_de(parte)
        textos = ["".join(t for _, t in segs) for segs in _parrafos(raiz)]
        paginas.append(Pagina(i, "docx", "\n".join(textos), extra={"parte": str(parte.partname)}))
    avisos = []
    imagenes = _imagenes_word(d)
    no_legibles = 0
    for k, parte in enumerate(imagenes):
        if cancelado():
            raise Cancelado()
        progreso(k / max(1, len(imagenes)) * 0.9, f"Revisando imágenes del Word ({k + 1} de {len(imagenes)})")
        try:
            img = Image.open(io.BytesIO(parte.blob))
            img.load()
        except Exception:
            no_legibles += 1
            continue
        if getattr(img, "n_frames", 1) != 1:
            raise ValueError("Convierte las imágenes animadas del Word a PNG antes de analizar.")
        pagina = _pagina_imagen(img.convert("RGB"), 1000+k, "docx_img", categorias)
        pagina.extra["parte"] = str(parte.partname)
        paginas.append(pagina)
    otras = sum(1 for p in d.part.package.iter_parts()
                if p.content_type.startswith("image/") and p.content_type not in _FORMATOS_IMG_WORD
                and not str(p.partname).startswith("/docProps"))
    if otras + no_legibles:
        raise ValueError("Hay imágenes de Word que no se pueden revisar. Convierte el documento a PDF.")
    return Documento(ruta, "docx", paginas, avisos=avisos, num_paginas=len(paginas))


def _leer_texto(ruta) -> Tuple[str, str]:
    with open(ruta, "rb") as f:
        bruto = f.read()
    for cod in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return bruto.decode(cod), cod
        except UnicodeDecodeError:
            continue
    return bruto.decode("latin-1", errors="replace"), "latin-1"


def _analizar_plano(ruta) -> Documento:
    texto, cod = _leer_texto(ruta)
    return Documento(ruta, "plano", [Pagina(0, "plano", texto, extra={"codificacion": cod})], num_paginas=1)


# ====================================================================== generación

def ruta_salida(ruta: str, opciones: Opciones, ext: Optional[str] = None) -> str:
    carpeta = opciones.carpeta_salida or os.path.dirname(ruta)
    base, ext0 = os.path.splitext(os.path.basename(ruta))
    if opciones.renombrar:
        base = "Documento"
    ext = ext or ext0
    destino = os.path.join(carpeta, f"{base}_anonimizado{ext}")
    k = 2
    while os.path.lexists(destino):
        destino = os.path.join(carpeta, f"{base}_anonimizado ({k}){ext}")
        k += 1
    return destino


def hallazgos_activos(doc: Documento, excluidos: Set[Tuple[str, str]]) -> List[List[Hallazgo]]:
    return [[h for h in pag if h.clave not in excluidos and (doc.ruta, *h.clave) not in excluidos] for pag in doc.hallazgos]


def generar(doc: Documento, excluidos: Set[Tuple[str, str]], opciones: Opciones,
            progreso: Optional[Progreso] = None) -> str:
    progreso = progreso or (lambda f, m: None)
    activos = hallazgos_activos(doc, excluidos)
    carpeta = opciones.carpeta_salida or os.path.dirname(os.path.abspath(doc.ruta))
    if verificacion.huella(doc.ruta) != doc.huella:
        raise ValueError("El original ha cambiado. Analízalo de nuevo.")
    with tempfile.TemporaryDirectory(dir=carpeta, prefix=".anon-") as tmp:
        copia = _escribir(doc, activos, replace(opciones, carpeta_salida=tmp), progreso)
        if verificacion.huella(doc.ruta) != doc.huella:
            raise ValueError("El original ha cambiado durante la generación.")
        verificacion.comprobar(copia, doc, activos)
        while True:
            destino = ruta_salida(doc.ruta, opciones, os.path.splitext(copia)[1])
            try:
                # Ambas operaciones fallan si alguien ya ha ocupado el nombre.
                if os.name == "nt":
                    os.rename(copia, destino)
                else:
                    os.link(copia, destino)
                return destino
            except FileExistsError:
                continue


def _escribir(doc, activos, opciones, progreso):
    if doc.tipo in ("xlsx", "odt"):
        from . import oficina
        return oficina.generar(doc, activos, opciones)
    if doc.tipo == "pdf":
        return _generar_pdf(doc, activos, opciones, progreso)
    if doc.tipo == "imagen":
        return _generar_imagen(doc, activos, opciones, progreso)
    if doc.tipo == "docx":
        return _generar_docx(doc, activos, opciones)
    return _generar_plano(doc, activos, opciones)


_PUNTUACION = set(" \t,.;:()[]{}\"'«»¿?¡!-")


def _rects_de(pagina: Pagina, hallazgos: Sequence[Hallazgo], margen: float,
              margen_x: Optional[float] = None) -> List[Rect]:
    """Convierte intervalos de texto en rectángulos (uno por línea)."""
    rects = [pagina.extra["cajas"][h.texto] for h in hallazgos if h.inicio < 0]
    unidades = pagina.unidades
    if not unidades:
        return rects
    inicios = [u.ini for u in unidades]
    import bisect
    for h in hallazgos:
        if h.inicio < 0:
            continue
        k = max(0, bisect.bisect_right(inicios, h.inicio) - 1)
        actual: Optional[List[float]] = None
        while k < len(unidades) and unidades[k].ini < h.fin:
            u = unidades[k]
            k += 1
            if u.fin <= h.inicio:
                continue
            x0, y0, x1, y1 = u.rect
            n = max(1, u.fin - u.ini)
            a = max(h.inicio, u.ini) - u.ini
            b = min(h.fin, u.fin) - u.ini
            if a > 0 or b < n:  # tramo parcial de una palabra
                palabra = pagina.texto[u.ini:u.fin]
                # si lo que queda fuera es solo puntuación, se tacha la palabra entera
                if all(c in _PUNTUACION for c in palabra[:a]):
                    a = 0
                if all(c in _PUNTUACION for c in palabra[b:]):
                    b = n
            if a > 0 or b < n:
                ancho = x1 - x0
                medio = ancho / n * 0.5 if n > 1 and u.fin - u.ini > 1 and pagina.modo != "texto" else 0
                nx0 = x0 + ancho * a / n - (medio if a > 0 else 0)
                nx1 = x0 + ancho * b / n + (medio if b < n else 0)
                x0, x1 = max(x0, nx0), min(x1, nx1)
            if actual and abs(((y0 + y1) / 2) - ((actual[1] + actual[3]) / 2)) < max(y1 - y0, actual[3] - actual[1]) * 0.6 \
                    and x0 >= actual[0] - 2:
                actual[0], actual[1] = min(actual[0], x0), min(actual[1], y0)
                actual[2], actual[3] = max(actual[2], x1), max(actual[3], y1)
            else:
                if actual:
                    rects.append(tuple(actual))
                actual = [x0, y0, x1, y1]
        if actual:
            rects.append(tuple(actual))
    mx = margen if margen_x is None else margen_x
    return [(r[0] - mx, r[1] - margen, r[2] + mx, r[3] + margen) for r in rects]


def _tachar_imagen(img: Image.Image, rects: Sequence[Rect], giro: int = 0) -> Image.Image:
    if giro:
        img = img.rotate(giro, expand=True)
    dibujo = ImageDraw.Draw(img)
    for r in rects:
        dibujo.rectangle([int(r[0]), int(r[1]), int(r[2] + 0.999), int(r[3] + 0.999)], fill=(0, 0, 0))
    if giro:
        img = img.rotate(-giro, expand=True)
    return img


def _a_jpeg(img: Image.Image) -> bytes:
    muestra = img.convert("RGB").resize((max(1, img.width // 8), max(1, img.height // 8)))
    r, g, b = muestra.split()
    # diferencia máxima entre canales: si es pequeña, la imagen es en la práctica gris
    dif = max(ImageChops.difference(r, g).getextrema()[1], ImageChops.difference(g, b).getextrema()[1],
              ImageChops.difference(r, b).getextrema()[1])
    gris = dif <= 18
    salida = io.BytesIO()
    (img.convert("L") if gris else img).save(salida, format="JPEG", quality=80, optimize=True)
    return salida.getvalue()


def _capa_texto(pagina_pdf, pag: Pagina, ocultos: Sequence[Hallazgo], escala: float) -> None:
    """Añade texto invisible (seleccionable y buscable) con las palabras no tachadas."""
    lineas = pag.extra.get("lineas") or []
    if not lineas:
        return
    try:
        fuente = fitz.Font("helv")
        escritor = fitz.TextWriter(pagina_pdf.rect)
        idx = 0

        def volcar(tramo):
            if not tramo:
                return
            texto = " ".join(p.texto for p in tramo)
            x0, x1 = tramo[0].x0 * escala, tramo[-1].x1 * escala
            y0 = min(p.y0 for p in tramo) * escala
            y1 = max(p.y1 for p in tramo) * escala
            alto = y1 - y0
            tam = max(2.0, alto * 0.82)
            ancho_txt = fuente.text_length(texto, fontsize=tam) or 1
            tam = max(1.5, min(tam * 1.5, tam * (x1 - x0) / ancho_txt))
            escritor.append((x0, y1 - alto * 0.2), texto, font=fuente, fontsize=tam)

        for linea in lineas:
            tramo = []
            for p in linea:
                if idx >= len(pag.unidades):
                    break
                u = pag.unidades[idx]
                idx += 1
                if any((h.inicio < u.fin and u.ini < h.fin) or
                       (h.inicio < 0 and fitz.Rect(u.rect).intersects(pag.extra["cajas"][h.texto]))
                       for h in ocultos):
                    volcar(tramo)
                    tramo = []
                else:
                    tramo.append(p)
            volcar(tramo)
        escritor.write_text(pagina_pdf, render_mode=3)
    except Exception as exc:
        raise ValueError("Falló la creación de la capa de texto.") from exc


def _limpiar_metadatos_pdf(pdf) -> None:
    pdf.set_metadata({})
    pdf.del_xml_metadata()
    pdf.set_toc([])
    for nombre in list(pdf.embfile_names()):
        pdf.embfile_del(nombre)


def _posiciones_intactas(pag: Pagina, hs: Sequence[Hallazgo], pagina_pdf) -> bool:
    """Comprueba que el texto no tachado conserva su posición tras la redacción.

    Con algunas fuentes incrustadas MuPDF desplaza ligeramente el texto que sigue
    a lo eliminado; en ese caso la página se rehace como imagen."""
    def cubierto(u):
        return any(h.inicio < u.fin and u.ini < h.fin for h in hs)
    antes = [(pag.texto[u.ini:u.fin], u.rect) for u in pag.unidades
             if not cubierto(u) and pag.texto[u.ini:u.fin].strip()]
    texto2, unidades2 = _texto_digital(pagina_pdf)
    despues = [(texto2[u.ini:u.fin], u.rect) for u in unidades2 if texto2[u.ini:u.fin].strip()]
    if len(antes) != len(despues):
        return False
    for (c1, r1), (c2, r2) in zip(antes, despues):
        if c1 != c2 or abs(r1[0] - r2[0]) > 0.3 or abs(r1[1] - r2[1]) > 0.3:
            return False
    return True


def _pagina_rasterizada(salida, p_fuente, rects_px, rects_pdf, dpi: int, buscable: bool) -> None:
    """Rehace una página digital como imagen tachada (con texto invisible opcional)."""
    img = _renderizar(p_fuente, dpi)
    _tachar_imagen(img, rects_px)
    nueva = salida.new_page(width=p_fuente.rect.width, height=p_fuente.rect.height)
    nueva.insert_image(nueva.rect, stream=_a_jpeg(img))
    if not buscable:
        return
    try:
        fuente = fitz.Font("helv")
        escritor = fitz.TextWriter(nueva.rect)
        rot = p_fuente.rotation_matrix
        # Rehacer la capa con las palabras que quedan después de la redacción real.
        if rects_pdf and not p_fuente.parent.get_ocgs():
            for rect in rects_pdf:
                p_fuente.add_redact_annot(rect)
            p_fuente.apply_redactions(images=0, graphics=0)
            rects_pdf = []
        for w in p_fuente.get_text("words"):
            r = fitz.Rect(w[:4])
            if any(r.intersects(fitz.Rect(x)) for x in rects_pdf):
                continue
            rr = r * rot
            tam = max(2.0, rr.height * 0.8)
            ancho = fuente.text_length(w[4], fontsize=tam) or 1
            tam = max(1.5, min(tam * 1.5, tam * rr.width / ancho))
            escritor.append((rr.x0, rr.y1 - rr.height * 0.2), w[4], font=fuente, fontsize=tam)
        escritor.write_text(nueva, render_mode=3)
    except Exception as exc:
        raise ValueError("Error al reconstruir la página.") from exc


def _generar_pdf(doc: Documento, activos, opciones: Opciones, progreso) -> str:
    original = _abrir_pdf(doc.ruta)
    copia = None  # segunda copia intacta, solo si hace falta rasterizar
    salida = fitz.open()
    por_pagina: Dict[int, List[Tuple[Pagina, List[Hallazgo]]]] = {}
    for pag, hs in zip(doc.paginas, activos):
        por_pagina.setdefault(pag.indice, []).append((pag, hs))
    n = len(original)
    rasterizadas = 0
    try:
        for i in range(n):
            progreso(i / max(n, 1), f"Generando página {i + 1} de {n}")
            p_orig = original[i]
            entradas = por_pagina.get(i, [])
            modo_ocr = next(((p, hs) for p, hs in entradas if p.modo == "ocr"), None)
            if modo_ocr:
                pag, hs = modo_ocr
                img = _renderizar(p_orig, pag.dpi)
                margen = pag.dpi / 72.0 * 1.2
                giro = pag.extra.get("giro", 0)
                img = _tachar_imagen(img, _rects_de(pag, hs, margen), giro)
                nueva = salida.new_page(width=p_orig.rect.width, height=p_orig.rect.height)
                nueva.insert_image(nueva.rect, stream=_a_jpeg(img))
                if opciones.pdf_buscable and not giro:
                    _capa_texto(nueva, pag, hs, 72.0 / pag.dpi)
                continue

            esc = opciones.dpi / 72.0
            a_px = p_orig.rotation_matrix * fitz.Matrix(esc, esc)
            rects_pdf: List[fitz.Rect] = []
            rects_px: List[fitz.Rect] = []
            pag_texto, hs_texto = None, []
            for pag, hs in entradas:
                if not hs:
                    continue
                if pag.modo == "texto":
                    pag_texto, hs_texto = pag, hs
                    for r in _rects_de(pag, hs, 0.3, margen_x=-0.35):
                        rects_pdf.append(fitz.Rect(r))
                        rects_px.append(fitz.Rect(r[0] - 0.6, r[1] - 0.4, r[2] + 0.6, r[3] + 0.4) * a_px)
                elif pag.modo == "ocr_img":
                    e = 72.0 / pag.dpi
                    for r in _rects_de(pag, hs, pag.dpi / 72.0 * 1.2):
                        rects_px.append(fitz.Rect(r))
                        rects_pdf.append(fitz.Rect(r[0] * e, r[1] * e, r[2] * e, r[3] * e) * p_orig.derotation_matrix)
            # No importar recursos originales con capas, recortes, fotos o contenido oculto.
            if (original.get_ocgs() or p_orig.cropbox != p_orig.mediabox or p_orig.get_images()
                    or p_orig.get_image_info() or p_orig.get_xobjects() or _texto_invisible(p_orig)
                    or p_orig.get_drawings() or any(p.extra.get("visuales") for p, _ in entradas)
                    or original.xref_get_key(p_orig.xref, "Metadata")[0] != "null"):
                _pagina_rasterizada(salida, p_orig, rects_px, rects_pdf, opciones.dpi,
                                    opciones.pdf_buscable and not _texto_invisible(p_orig) and not original.get_ocgs())
                rasterizadas += 1
                continue
            if rects_pdf:
                for r in rects_pdf:
                    p_orig.add_redact_annot(r, fill=(0, 0, 0))
                p_orig.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS,
                                        graphics=getattr(fitz, "PDF_REDACT_LINE_ART_NONE", 0))
                if pag_texto is not None and not _posiciones_intactas(pag_texto, hs_texto, p_orig):
                    if copia is None:
                        copia = _abrir_pdf(doc.ruta)
                    _pagina_rasterizada(salida, copia[i], [tuple(r) for r in rects_px], rects_pdf,
                                        opciones.dpi, opciones.pdf_buscable)
                    rasterizadas += 1
                    continue
            salida.insert_pdf(original, from_page=i, to_page=i, links=False, annots=False)
        _limpiar_metadatos_pdf(salida)
        destino = ruta_salida(doc.ruta, opciones, ".pdf")
        salida.save(destino, garbage=4, deflate=True, clean=True)
    finally:
        salida.close()
        original.close()
        if copia is not None:
            copia.close()
    if rasterizadas:
        doc.avisos.append(f"{rasterizadas} página(s) digital(es) se han rehecho como imagen para conservar la maquetación.")
    return destino


def _generar_imagen(doc: Documento, activos, opciones: Opciones, progreso) -> str:
    marcos = _fotogramas(doc.ruta)
    resultado = []
    for img, pag, hs in zip(marcos, doc.paginas, activos):
        margen = max(2.0, max(img.size) / 900)
        resultado.append(_tachar_imagen(img, _rects_de(pag, hs, margen), pag.extra.get("giro", 0)))
    ext = os.path.splitext(doc.ruta)[1].lower()
    if len(resultado) > 1:
        destino = ruta_salida(doc.ruta, opciones, ".pdf")
        with fitz.open() as pdf:
            for img in resultado:
                pagina = pdf.new_page(width=img.width * 72/300, height=img.height * 72/300)
                pagina.insert_image(pagina.rect, stream=_a_jpeg(img))
            pdf.save(destino)
        return destino
    destino = ruta_salida(doc.ruta, opciones)
    formato = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".tif": "TIFF", ".tiff": "TIFF",
               ".bmp": "BMP", ".webp": "WEBP"}.get(ext, "PNG")
    limpia = Image.new(resultado[0].mode, resultado[0].size)
    limpia.paste(resultado[0])  # copia sin EXIF ni otros metadatos
    params = {"quality": 92} if formato in ("JPEG", "WEBP") else {}
    limpia.save(destino, format=formato, **params)
    return destino


def _marcador(cat: str) -> str:
    return CATEGORIAS.get(cat, ("", "[OCULTO]", True))[1]


def _sustituir(texto: str, hallazgos: Sequence[Hallazgo]) -> str:
    for h in sorted(hallazgos, key=lambda h: h.inicio, reverse=True):
        texto = texto[:h.inicio] + _marcador(h.categoria) + texto[h.fin:]
    return texto


def _generar_plano(doc: Documento, activos, opciones: Opciones) -> str:
    texto, _ = _leer_texto(doc.ruta)
    destino = ruta_salida(doc.ruta, opciones)
    with open(destino, "w", encoding="utf-8") as f:
        f.write(_sustituir(texto, activos[0]))
    return destino


def _limpiar_xml_word(raiz) -> None:
    from lxml import etree
    for el in list(raiz.iter()):
        if not isinstance(el.tag, str) and el.getparent() is not None:
            el.getparent().remove(el)
            continue
        if not isinstance(el.tag, str):
            continue
        local = etree.QName(el).localname
        if local in {"del", "moveFrom", "delText", "instrText", "delInstrText", "attachedTemplate",
                     "dataBinding", "commentRangeStart", "commentRangeEnd", "commentReference",
                     "ffData", "docVars", "mailMerge", "trackRevisions", "bookmarkStart", "bookmarkEnd"}:
            el.getparent().remove(el)
            continue
        for attr in list(el.attrib):
            nombre = etree.QName(attr).localname
            if nombre in {"date", "dateUtc", "instr", "tooltip", "anchor"} or (
                    nombre == "name" and local in {"docPr", "cNvPr"}):
                del el.attrib[attr]
            elif nombre in ("author", "initials", "userId", "providerId"):
                el.set(attr, "Anónimo" if nombre == "author" else "")
            elif nombre in ("descr", "title", "alt") and local in ("docPr", "cNvPr", "shape", "imagedata", "rect"):
                del el.attrib[attr]



def _generar_docx(doc: Documento, activos, opciones: Opciones) -> str:
    import docx
    from docx.oxml.ns import qn
    from lxml import etree

    d = docx.Document(doc.ruta)
    partes = _partes_word(d)
    por_parte = {p.extra.get("parte"): (p, hs) for p, hs in zip(doc.paginas, activos) if p.modo == "docx"}
    for parte in partes:
        if str(parte.partname) not in por_parte:
            continue
        pag, hs = por_parte[str(parte.partname)]
        raiz, es_blob = _xml_de(parte)
        parrafos = _parrafos(raiz)
        pos = 0
        for segmentos in parrafos:
            texto_p = "".join(t for _, t in segmentos)
            ini_p, fin_p = pos, pos + len(texto_p)
            pos = fin_p + 1
            locales = [(max(h.inicio, ini_p) - ini_p, min(h.fin, fin_p) - ini_p, h.categoria)
                       for h in hs if h.inicio < fin_p and h.fin > ini_p]
            if not locales:
                continue
            # posiciones de cada segmento dentro del párrafo
            offs = []
            p0 = 0
            for el, t in segmentos:
                offs.append((el, p0, p0 + len(t)))
                p0 += len(t)
            for s, e, cat in sorted(locales, reverse=True):
                afectados = [(el, a, b) for el, a, b in offs if el is not None and a < e and b > s]
                for idx, (el, a, b) in enumerate(afectados):
                    txt = el.text or ""
                    ls, le = max(s, a) - a, min(e, b) - a
                    if idx == 0:
                        nuevo = txt[:ls] + _marcador(cat) + txt[le:]
                    else:
                        nuevo = txt[:ls] + txt[le:]
                    el.text = nuevo
                    el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                if afectados:
                    # recalcula desplazamientos de los segmentos modificados
                    offs2 = []
                    p0 = 0
                    for el, a, b in offs:
                        largo = len(el.text or "") if el is not None else (b - a)
                        offs2.append((el, p0, p0 + largo))
                        p0 += largo
                    offs = offs2
        if es_blob:
            parte._blob = etree.tostring(raiz, xml_declaration=True, encoding="UTF-8", standalone=True)

    # imágenes incrustadas: se tachan los píxeles y se guardan sin metadatos
    imagenes = {str(p.partname): p for p in _imagenes_word(d)}
    for pag, hs in zip(doc.paginas, activos):
        if pag.modo != "docx_img":
            continue
        parte = imagenes.get(pag.extra.get("parte"))
        if parte is None:
            continue
        original = Image.open(io.BytesIO(parte.blob))
        formato = _FORMATOS_IMG_WORD.get(parte.content_type, "PNG")
        modo = "RGBA" if original.mode in ("RGBA", "LA", "P") and formato in ("PNG", "WEBP", "GIF") else "RGB"
        img = original.convert("RGB")
        margen = max(2.0, max(img.size) / 900)
        img = _tachar_imagen(img, _rects_de(pag, hs, margen), pag.extra.get("giro", 0))
        if modo == "RGBA":
            alfa = original.convert("RGBA").getchannel("A")
            img = Image.composite(img, Image.new("RGB", img.size, "white"), alfa)
            img = _tachar_imagen(img, _rects_de(pag, hs, margen), pag.extra.get("giro", 0))
        salida = io.BytesIO()
        img.info.clear()
        img.save(salida, format=formato, **({"quality": 92} if formato in ("JPEG", "WEBP") else {}))
        parte._blob = salida.getvalue()

    # restos en todas las partes XML: autores, textos alternativos de imágenes y códigos de campo
    for parte in d.part.package.iter_parts():
        nombre = str(parte.partname)
        if not (nombre.startswith("/word/") and nombre.endswith(".xml")):
            continue
        raiz, es_blob = _xml_de(parte)
        _limpiar_xml_word(raiz)
        if es_blob:
            parte._blob = etree.tostring(raiz, xml_declaration=True, encoding="UTF-8", standalone=True)

    # El escritor de OPC solo guarda partes accesibles desde las relaciones restantes.
    paquete = d.part.package
    for parte in [paquete, *paquete.iter_parts()]:
        for rid, rel in list(parte.rels.items()):
            if rel.is_external:
                del parte.rels[rid]
                continue
            nombre = str(rel.target_part.partname)
            if nombre.startswith(("/docProps/", "/customXml/", "/word/comments", "/word/people",
                                  "/word/embeddings/", "/word/charts/", "/word/diagrams/", "/word/glossary/")):
                del parte.rels[rid]
    destino = ruta_salida(doc.ruta, opciones)
    d.save(destino)
    return destino


def vista_previa(doc, pag, hallazgo):
    """Miniatura bajo demanda de la zona seleccionada, sin escribir imágenes en disco."""
    if doc.tipo == "pdf":
        with _abrir_pdf(doc.ruta) as pdf:
            original = pdf[pag.indice]
            imagen = _renderizar(original, 110)
            if pag.modo == "texto":
                matriz = original.rotation_matrix * fitz.Matrix(110/72, 110/72)
            else:
                matriz = fitz.Matrix(110/pag.dpi, 110/pag.dpi)
    elif doc.tipo == "imagen":
        with Image.open(doc.ruta) as im:
            im.seek(pag.indice)
            imagen = ImageOps.exif_transpose(im).convert("RGB")
        matriz = fitz.Matrix(1, 1)
    elif pag.modo == "docx_img":
        import zipfile
        with zipfile.ZipFile(doc.ruta) as z:
            imagen = Image.open(io.BytesIO(z.read(pag.extra["parte"].lstrip("/")))).convert("RGB")
        matriz = fitz.Matrix(1, 1)
    else:
        return None
    if pag.extra.get("giro"):
        imagen = imagen.rotate(pag.extra["giro"], expand=True)
    dibujo = ImageDraw.Draw(imagen)
    for r in _rects_de(pag, [hallazgo], 2):
        dibujo.rectangle(tuple(fitz.Rect(r)*matriz), outline="#d42917", width=max(3, imagen.width//300))
    imagen.thumbnail((950, 1200))
    buf = io.BytesIO()
    imagen.save(buf, "PNG")
    return buf.getvalue()
