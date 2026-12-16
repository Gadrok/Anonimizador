"""OCR de Windows y de Mac con simuladores fieles a las API reales (winrt 4.2.1 y pyobjc 13.1).

Los simuladores reproducen las firmas de las librerías y sus restricciones (en Windows, get()
no se puede llamar desde un hilo STA, que es como Qt deja el hilo de la ventana) y leen el
texto con Tesseract, así que devuelven palabras y cajas reales. Comprueban que cada sistema usa
su propio motor, que "Comprobar el OCR" funciona desde la ventana, que la autoprueba pasa con
ese motor y qué ocurre si el motor falla. Necesitan Tesseract instalado para ejecutarse.
"""
import os
import shutil
import subprocess
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIM = os.path.join(RAIZ, "tests", "simuladores", "probar_plataforma.py")
APP = os.path.join(RAIZ, "app")


def _ejecutar(*args):
    return subprocess.run([sys.executable, SIM, *args], capture_output=True, text=True,
                          env=dict(os.environ, QT_QPA_PLATFORM="offscreen"))


@unittest.skipUnless(shutil.which("tesseract"), "hace falta Tesseract para simular los motores")
class OCRPorPlataforma(unittest.TestCase):
    def test_windows_usa_ocr_de_windows(self):
        r = _ejecutar("win", APP)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("motor elegido · OCR de Windows", r.stdout)

    def test_mac_usa_apple_vision(self):
        r = _ejecutar("mac", APP)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("motor elegido · Apple Vision", r.stdout)

    def test_windows_recurre_a_tesseract_si_falla(self):
        self.assertEqual(_ejecutar("win", APP, "--falla", "--con-tesseract").returncode, 0)

    def test_avisa_si_falla_sin_alternativa(self):
        self.assertEqual(_ejecutar("win", APP, "--falla").returncode, 0)
        self.assertEqual(_ejecutar("mac", APP, "--falla").returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
