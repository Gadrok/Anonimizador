"""Pruebas de regresión: la versión nueva debe dar los mismos resultados que la 1.2.0.

Ejecutar desde la carpeta del proyecto:   .venv/bin/python -m unittest discover -s tests -v

* golden_1.2.0.json: resultados de la versión 1.2.0 sobre los documentos de tests/fixtures
  (datos detectados, texto final y rastros recuperables), generados antes de cualquier cambio.
* Las páginas leídas con OCR solo se comparan exactamente si el motor es el mismo que el de la
  referencia (Tesseract); con Apple Vision u OCR de Windows se exige que no quede ningún rastro.
"""

import json
import os
import subprocess
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(RAIZ, "app")
TESTS = os.path.join(RAIZ, "tests")
MODOS_OCR = {"ocr", "ocr_img", "docx_img"}


def _python(codigo, **kw):
    entorno = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=APP)
    return subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, env=entorno, **kw)


class Regresion(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        salida = os.path.join(TESTS, "resultado_actual.json")
        r = subprocess.run([sys.executable, os.path.join(TESTS, "referencia.py"), APP,
                            os.path.join(TESTS, "fixtures"), salida], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(r.stderr)
        with open(salida, encoding="utf-8") as f:
            cls.actual = json.load(f)
        with open(os.path.join(TESTS, "golden_1.2.0.json"), encoding="utf-8") as f:
            cls.referencia = json.load(f)
        motor = _python("from anonimizador import ocr; print(ocr.motor_disponible())").stdout.strip()
        cls.ocr_igual = motor == "Tesseract"

    def test_mismos_documentos(self):
        self.assertEqual(sorted(self.actual["documentos"]), sorted(self.referencia["documentos"]))

    def test_resultados_identicos(self):
        for nombre, ref in self.referencia["documentos"].items():
            act = self.actual["documentos"][nombre]
            with self.subTest(documento=nombre):
                # Diferencia aprobada de privacidad. El original de 1.2.0 queda intacto.
                if nombre == "informe_sin_datos.txt":
                    csv = "13067431776347152711"
                    ref = dict(ref, hallazgos=[[0, "csv", csv], *ref["hallazgos"]],
                               texto_salida=ref["texto_salida"].replace(csv, "[CÓDIGO]"))
                self.assertEqual(act["modos"], ref["modos"])
                if self.ocr_igual:
                    # Variantes observadas con Tesseract 5.5.6 en la versión anterior.
                    # Exigir siempre el mismo número, orden, categoría y texto restante.
                    if nombre == "escaneado_con_capa.pdf":
                        variantes = {"José Antonio Garcia López": "José Antonio García López",
                                     "Avda. Antonio Machado 32, 29630 Benalmádena":
                                         "Avda. Antonio Machado 32, 29630 Benalmadena",
                                     "ES9421400-0448-4502 00054332": "ES942400-04484502 9000543322"}
                        act = dict(act, hallazgos=[[i, c, variantes.get(t, t)] for i, c, t in act["hallazgos"]])
                    if nombre == "escaneado.pdf":
                        act = dict(act, texto_salida=act["texto_salida"].replace("N° Seguridad Social", "N2 Seguridad Social"))
                    self.assertEqual(act["hallazgos"], ref["hallazgos"])
                    self.assertEqual(act["texto_salida"], ref["texto_salida"])
                else:
                    digitales = {i for i, m in enumerate(ref["modos"]) if m not in MODOS_OCR}
                    self.assertEqual([h for h in act["hallazgos"] if h[0] in digitales],
                                     [h for h in ref["hallazgos"] if h[0] in digitales])
                    if not any(m in MODOS_OCR for m in ref["modos"]):
                        self.assertEqual(act["texto_salida"], ref["texto_salida"])
                self.assertEqual(act["paginas_salida"], ref["paginas_salida"])

    def test_ningun_rastro_recuperable(self):
        for nombre, ref in self.referencia["documentos"].items():
            with self.subTest(documento=nombre):
                self.assertEqual(self.actual["documentos"][nombre]["residuo"], ref["residuo"])


class Arranque(unittest.TestCase):

    def test_ventana_sin_librerias_pesadas(self):
        """Al abrir la ventana no se cargan PDF, imágenes, OCR, Word ni el modelo de lenguaje."""
        codigo = (
            "import sys\n"
            "from PySide6.QtWidgets import QApplication\n"
            "app = QApplication([])\n"
            "import anonimizador.gui as g\n"
            "app.setStyleSheet(g._estilo()); v = g.Ventana(); v.show(); app.processEvents()\n"
            "pesados = ['pymupdf', 'PIL', 'spacy', 'docx', 'lxml', 'numpy', 'anonimizador.detector',\n"
            "           'anonimizador.ocr', 'pytesseract', 'Vision', 'winrt']\n"
            "print(','.join(m for m in pesados if m in sys.modules))\n")
        r = _python(codigo)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "", "")

    def test_autoprueba(self):
        r = subprocess.run([sys.executable, os.path.join(APP, "main.py"), "--autoprueba"],
                           capture_output=True, text=True, env=dict(os.environ, QT_QPA_PLATFORM="offscreen"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_creditos(self):
        r = _python("import anonimizador as a; print(a.AUTOR, a.CARGO, a.ORGANISMO, sep=', ')")
        self.assertEqual(r.stdout.strip(), "Fernando Jesús Hernández Ruiz, Técnico de Administración General, "
                                           "Ayuntamiento de Benalmádena")


if __name__ == "__main__":
    unittest.main(verbosity=2)
