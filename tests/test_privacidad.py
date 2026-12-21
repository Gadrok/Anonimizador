"""Pruebas forenses con datos ficticios. Se inspeccionan los contenedores ya cerrados."""
import io

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import docx
import openpyxl
import pymupdf as fitz
from PIL import Image, ImageDraw
import zxingcpp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from anonimizador import documentos as D, oficina, ocr
from anonimizador.detector import Detector


class Privacidad(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.det = Detector(usar_spacy=False)
        self.op = D.Opciones(renombrar=True)

    def analizar(self, ruta):
        return D.analizar(str(ruta), self.det, self.op)

    def copiar(self, ruta):
        antes = ruta.read_bytes()
        salida = Path(D.generar(self.analizar(ruta), set(), self.op))
        self.assertEqual(antes, ruta.read_bytes())
        self.assertNotIn("Yolanda", salida.name)
        return salida

    def test_deteccion(self):
        for valor, cat in [("Avenida de Andalucía nº 14", "direccion"), ("Calle de la Paz 5", "direccion"),
                           ("Plaza de la Mezquita, 3, 29630", "direccion"),
                           ("Avda. de la Constitución, 12, 3º B", "direccion"),
                           ("YURENA OJEDA CABRERA", "nombre"), ("l2345678Z", "dni")]:
            with self.subTest(valor=valor):
                self.assertIn((cat, valor), [(h.categoria, h.texto) for h in self.det.analizar_texto(valor)])
        self.assertEqual([h.categoria for h in self.det.analizar_texto("NRP: 12345ABC\nCSV: ABCD123456")],
                         ["nrp", "csv"])
        self.assertFalse(self.det.analizar_texto("discapacidad del 33 %"))

    def test_sugerencia_no_absorbe_dni(self):
        det = Detector(categorias={"dni", "sensible"}, usar_spacy=False)
        hs = det.analizar_texto("Diagnóstico reservado. DNI 12345678Z")
        self.assertIn(("dni", "12345678Z"), [(h.categoria, h.texto) for h in hs])

    def test_excepcion_parcial(self):
        ruta = self.base/"Yolanda.txt"
        ruta.write_text("José García López, 29630 Benalmádena", encoding="utf-8")
        self.det = Detector(conservar=["José García", "Benalmádena"], usar_spacy=False)
        texto = self.copiar(ruta).read_text(encoding="utf-8")
        self.assertIn("José García", texto)
        self.assertIn("Benalmádena", texto)
        self.assertNotIn("López", texto)
        self.assertNotIn("29630", texto)

    def test_original_modificado_y_colision(self):
        ruta = self.base/"Yolanda.txt"
        ruta.write_text("DNI 12345678Z")
        doc = self.analizar(ruta)
        ruta.write_text("Cambio DNI 12345678Z")
        with self.assertRaises(ValueError):
            D.generar(doc, set(), self.op)
        primera = self.copiar(ruta)
        primera.write_text("otra copia")
        self.assertNotEqual(primera, self.copiar(ruta))
        self.assertEqual(primera.read_text(), "otra copia")

    def test_fallo_y_residuo_no_publican(self):
        ruta = self.base/"Yolanda.txt"
        ruta.write_text("DNI 12345678Z")
        with patch.object(D, "_sustituir", side_effect=lambda t, hs: t):
            with self.assertRaises(ValueError):
                self.copiar(ruta)
        with patch.object(D, "_sustituir", side_effect=OSError):
            with self.assertRaises(OSError):
                self.copiar(ruta)
        self.assertEqual(list(self.base.iterdir()), [ruta])

    def test_pdf_oculto_recorte_adjunto_y_metadatos(self):
        for caso in ("capa", "recorte", "invisible", "normal"):
            with self.subTest(caso=caso):
                ruta = self.base/(caso+".pdf")
                with fitz.open() as pdf:
                    p = pdf.new_page()
                    p.insert_text((30, 50), "DNI 12345678Z")
                    oc = pdf.add_ocg("Yolanda", on=False) if caso == "capa" else 0
                    if caso != "normal":
                        p.insert_text((30, 750), "Yolanda 12345678Z", oc=oc,
                                      render_mode=3 if caso == "invisible" else 0)
                    if caso == "recorte":
                        p.set_cropbox(fitz.Rect(0, 0, 595, 700))
                    pdf.embfile_add("Yolanda", b"12345678Z")
                    pdf.set_metadata({"author": "Yolanda"})
                    pdf.save(ruta)
                with fitz.open(self.copiar(ruta)) as pdf:
                    p = pdf[0]
                    p.set_cropbox(p.mediabox)
                    bruto = b"".join((pdf.xref_stream(i) or b"") + pdf.xref_object(i).encode()
                                     for i in range(1, pdf.xref_length())) + p.get_text().encode()
                    for dato in (b"Yolanda", b"12345678Z", b"31323334353637385a"):
                        self.assertNotIn(dato.lower(), bruto.lower())
                    self.assertFalse(pdf.get_ocgs() or pdf.embfile_count() or pdf.metadata["author"])

    def test_dni_pequeno_borra_pixeles(self):
        ruta = self.base/"dni.pdf"
        img = Image.new("RGB", (1000, 630), "white")
        ImageDraw.Draw(img).text((40, 100), "12345678Z", font_size=48, fill="black")
        buf = io.BytesIO()
        img.save(buf, "PNG")
        with fitz.open() as pdf:
            p = pdf.new_page()
            p.insert_text((40, 50), "Esta solicitud tiene un documento adjunto para verificar.")
            p.insert_image(fitz.Rect(72, 120, 312, 271.2), stream=buf.getvalue())
            pdf.save(ruta)
        with patch.object(ocr, "reconocer", return_value=[[ocr.PalabraOCR("12345678Z", 35, 90, 400, 165)]]):
            copia = self.copiar(ruta)
        with fitz.open(copia) as pdf:
            self.assertEqual(len(pdf[0].get_images()), 1)
            pix = pdf[0].get_pixmap(dpi=300)
            self.assertLess(max(pix.pixel(400, 620)), 10)

    def test_qr_real_sin_conservar_contenido(self):
        ruta = self.base/"qr.png"
        codigo = zxingcpp.create_barcode("12345678Z", zxingcpp.BarcodeFormat.QRCode)
        img = Image.fromarray(zxingcpp.write_barcode_to_image(codigo, scale=8))
        img.save(ruta)
        with patch.object(ocr, "reconocer", return_value=[]):
            doc = self.analizar(ruta)
            self.assertEqual(doc.hallazgos[0][0].categoria, "csv")
            self.assertNotIn("12345678Z", doc.hallazgos[0][0].texto)
            self.assertTrue(D.vista_previa(doc, doc.paginas[0], doc.hallazgos[0][0]))
            with patch.object(D, "_tachar_imagen", side_effect=lambda imagen, *args: imagen):
                with self.assertRaises(ValueError):
                    D.generar(doc, set(), self.op)
            with Image.open(self.copiar(ruta)) as resultado:
                self.assertFalse(zxingcpp.read_barcodes(resultado))

    def test_word_sin_exif_comentarios_ni_propiedades(self):
        ruta = self.base/"Yolanda.docx"
        word = docx.Document()
        p = word.add_paragraph("DNI 1234")
        p.add_run("5678Z")
        word.add_comment(p.runs, "Yolanda", author="Yolanda")
        word.core_properties.author = "Yolanda"
        img = Image.new("RGB", (100, 100), "white")
        exif = img.getexif()
        exif[315] = "Yolanda"
        buf = io.BytesIO()
        img.save(buf, "JPEG", exif=exif.tobytes())
        word.add_picture(buf)
        word.save(ruta)
        salida = self.copiar(ruta)
        with zipfile.ZipFile(salida) as z:
            self.assertFalse(any(n.startswith(("customXml/", "docProps/", "word/comments")) for n in z.namelist()))
            bruto = b"".join(z.read(n) for n in z.namelist())
            self.assertNotIn(b"Yolanda", bruto)
            self.assertNotIn(b"5678Z", bruto)
        self.assertIn("[DNI]", docx.Document(salida).paragraphs[0].text)

    def test_excel_sin_formulas_ni_hojas_ocultas(self):
        ruta = self.base/"Yolanda.xlsx"
        libro = openpyxl.Workbook()
        hoja = libro.active
        hoja.title = "Yolanda"
        hoja["A1"] = "DNI 12345678Z"
        hoja["B2"] = '=CONCAT("Yolanda", "Ruiz")'
        hoja["C3"] = "=1+2"
        hoja["C3"].data_type = "s"
        hoja["D1"] = "oculto"
        hoja.column_dimensions["D"].hidden = True
        hoja["A4"] = "oculto"
        hoja.row_dimensions[4].hidden = True
        libro.create_sheet("Yolanda2").sheet_state = "hidden"
        libro.save(ruta)
        salida = self.copiar(ruta)
        copia = openpyxl.load_workbook(salida)
        self.assertEqual(copia.sheetnames, ["Hoja 1"])
        self.assertEqual(copia.active["A1"].value, "DNI [DNI]")
        for pos in ("B2", "D1", "A4"):
            self.assertIsNone(copia.active[pos].value)
        self.assertEqual(copia.active["C3"].data_type, "s")

    def test_odt(self):
        ruta = self.base/"Yolanda.odt"
        with zipfile.ZipFile(ruta, "w") as z:
            oficina._guardar_odt(z, "DNI 12345678Z\nTexto")
            z.writestr("meta.xml", "Yolanda")
        salida = self.copiar(ruta)
        self.assertEqual(oficina._parrafos(salida), ["DNI [DNI]", "Texto"])
        with zipfile.ZipFile(salida) as z:
            self.assertNotIn("meta.xml", z.namelist())
