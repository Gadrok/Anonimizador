"""Exportación conservadora de tablas y párrafos en contenedores nuevos."""
from dataclasses import replace
import io
import zipfile

from lxml import etree

from .documentos import Cancelado, Documento, Pagina, _sustituir, ruta_salida

TEXTO = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
MANIFIESTO = "{urn:oasis:names:tc:opendocument:xmlns:manifest:1.0}"
MIME = "application/vnd.oasis.opendocument.text"


def _xml(datos):
    return etree.fromstring(datos, etree.XMLParser(resolve_entities=False, no_network=True))


def _parrafos(ruta):
    with zipfile.ZipFile(ruta) as z:
        raiz = _xml(z.read("content.xml"))
    cuerpo = raiz.find(OFFICE+"body/"+OFFICE+"text")
    if cuerpo is None:
        raise ValueError("El documento no contiene texto OpenDocument.")
    for el in list(cuerpo.iter()):
        if el.tag in (OFFICE+"annotation", TEXTO+"tracked-changes"):
            el.getparent().remove(el)
        elif el.tag in (TEXTO+"s", TEXTO+"tab", TEXTO+"line-break"):
            el.text = " "
    return ["".join(el.itertext()) for el in cuerpo.iter(TEXTO+"p", TEXTO+"h")]


def analizar(ruta, tipo, cancelado):
    paginas = []
    if tipo == "odt":
        paginas.append(Pagina(0, tipo, "\n".join(_parrafos(ruta))))
        aviso = "La copia ODT conserva solo los párrafos del cuerpo. Revisa tablas y saltos de línea."
    else:
        import openpyxl
        libro = openpyxl.load_workbook(ruta, data_only=True, keep_links=False)
        try:
            for hoja in libro.worksheets:
                if hoja.sheet_state != "visible":
                    continue
                valores, posiciones = [], []
                ocultas = [(d.min or 1, d.max or 16384) for d in hoja.column_dimensions.values() if d.hidden]
                for i, fila in enumerate(hoja.iter_rows(), 1):
                    if cancelado():
                        raise Cancelado()
                    fila_info = hoja.row_dimensions.get(i)
                    if fila_info and fila_info.hidden:
                        continue
                    for celda in fila:
                        if celda.value is not None and not any(a <= celda.column <= b for a, b in ocultas):
                            posiciones.append(celda.coordinate)
                            valores.append(str(celda.value).replace("\r", " ").replace("\n", " "))
                paginas.append(Pagina(len(paginas), tipo, "\n".join(valores), extra={"celdas": posiciones}))
        finally:
            libro.close()
        aviso = ("Excel conserva solo valores visibles como texto. Se descartan filas, columnas y hojas ocultas. "
                 "Se omiten imágenes, formatos y fórmulas sin valor guardado.")
    if not any(p.texto.strip() for p in paginas):
        raise ValueError("No hay texto o valores para exportar. Convierte el documento a PDF.")
    return Documento(ruta, tipo, paginas, avisos=[aviso], num_paginas=len(paginas))


def _guardar_odt(z, texto):
    z.writestr("mimetype", MIME, compress_type=zipfile.ZIP_STORED)
    raiz = etree.Element(OFFICE+"document-content", nsmap={"office": OFFICE[1:-1], "text": TEXTO[1:-1]})
    raiz.set(OFFICE+"version", "1.2")
    cuerpo = etree.SubElement(etree.SubElement(raiz, OFFICE+"body"), OFFICE+"text")
    for linea in texto.split("\n"):
        etree.SubElement(cuerpo, TEXTO+"p").text = linea
    z.writestr("content.xml", etree.tostring(raiz, encoding="UTF-8"))
    manifiesto = etree.Element(MANIFIESTO+"manifest", nsmap={"manifest": MANIFIESTO[1:-1]})
    manifiesto.set(MANIFIESTO+"version", "1.2")
    for ruta, tipo in (("/", MIME), ("content.xml", "text/xml")):
        entrada = etree.SubElement(manifiesto, MANIFIESTO+"file-entry")
        entrada.set(MANIFIESTO+"full-path", ruta)
        entrada.set(MANIFIESTO+"media-type", tipo)
    z.writestr("META-INF/manifest.xml", etree.tostring(manifiesto))


def _guardar_excel(z, doc, activos):
    import openpyxl
    libro = openpyxl.Workbook()
    for i, (p, grupo) in enumerate(zip(doc.paginas, activos)):
        hoja = libro.create_sheet() if i else libro.active
        hoja.title = f"Hoja {i+1}"
        inicio = 0
        j = 0
        for pos, texto in zip(p.extra["celdas"], p.texto.split("\n")):
            fin = inicio + len(texto)
            while j < len(grupo) and grupo[j].fin <= inicio:
                j += 1
            locales = []
            for k in range(j, len(grupo)):
                h = grupo[k]
                if h.inicio >= fin:
                    break
                locales.append(replace(h, inicio=max(0, h.inicio-inicio), fin=min(fin, h.fin)-inicio))
            celda = hoja[pos]
            celda.value = _sustituir(texto, locales)
            celda.data_type = "s"
            inicio = fin+1
    buf = io.BytesIO()
    libro.save(buf)
    with zipfile.ZipFile(buf) as generado:
        for nombre in generado.namelist():
            if nombre.startswith("docProps/"):
                continue
            datos = generado.read(nombre)
            if nombre in ("_rels/.rels", "[Content_Types].xml"):
                raiz = _xml(datos)
                for el in list(raiz):
                    if any("docProps/" in v for v in el.attrib.values()):
                        raiz.remove(el)
                datos = etree.tostring(raiz)
            z.writestr(nombre, datos)


def generar(doc, activos, opciones):
    destino = ruta_salida(doc.ruta, opciones)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        if doc.tipo == "odt":
            _guardar_odt(z, _sustituir(doc.paginas[0].texto, activos[0]))
        else:
            _guardar_excel(z, doc, activos)
    return destino
