"""Ejecuta el OCR del Anonimizador como si estuviera en Windows o en macOS, con los simuladores.

Uso: python probar_plataforma.py <win|mac> <carpeta app> [--con-tesseract] [--falla]
Imprime una línea por comprobación: OK/MAL y detalle.
"""
import json
import os
import sys
import threading
import time

plataforma, app = sys.argv[1], sys.argv[2]
con_tesseract = "--con-tesseract" in sys.argv
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(AQUI, "win" if plataforma == "win" else "mac"))
sys.path.insert(0, app)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
if "--falla" in sys.argv:
    os.environ["SIM_OCR_FALLA"] = "1"

import tesseract_comun  # noqa: E402  (el simulador lee con Tesseract)
from PySide6.QtWidgets import QApplication  # noqa: E402

qapp = QApplication([])
if plataforma == "win":
    os.environ["SIM_HILO_PRINCIPAL_STA"] = "1"   # como en Windows: Qt deja el hilo de la ventana en STA
if not con_tesseract:
    sys.modules["pytesseract"] = None             # la app no tiene Tesseract (Mac: excluido; Windows: no instalado)


class _SysSimulado:
    """El módulo de OCR ve la plataforma simulada; el resto de Python sigue viendo Linux."""
    platform = "win32" if plataforma == "win" else "darwin"
    def __getattr__(self, nombre):
        return getattr(sys, nombre)

resultados = []


def comprobar(nombre, ok, detalle=""):
    resultados.append((nombre, bool(ok), detalle))
    print(f"[{'OK ' if ok else 'MAL'}] {nombre}" + (f" · {detalle}" if detalle else ""), flush=True)


from anonimizador import ocr  # noqa: E402
ocr.sys = _SysSimulado()

# 1. motor elegido
motor = ocr.motor_disponible()
esperado = {"win": "OCR de Windows", "mac": "Apple Vision"}[plataforma]
if "--falla" in sys.argv and con_tesseract:
    comprobar("motor elegido", motor == esperado, motor)
else:
    comprobar("motor elegido", motor == esperado, motor)

# 2. el motor del sistema es el que lee (no Tesseract directamente)
llamadas_tess_app = {"n": 0}
_tess_original = ocr._tesseract
def _espia(img):
    llamadas_tess_app["n"] += 1
    return _tess_original(img)
ocr._tesseract = _espia

from anonimizador import diagnostico  # noqa: E402
t0 = time.perf_counter()
try:
    informe = diagnostico.informe()          # desde el hilo de la ventana (STA en Windows)
except Exception as e:  # noqa: BLE001
    informe = f"EXCEPCIÓN {e}"
linea_res = [l for l in informe.splitlines() if l.startswith("RESULTADO") or "ERROR" in l]
if "--falla" in sys.argv:
    if con_tesseract:
        comprobar("si el motor falla, recurre a Tesseract", "RESULTADO: correcto" in informe and llamadas_tess_app["n"] > 0,
                  f"{linea_res[:1]} · llamadas a Tesseract de la app: {llamadas_tess_app['n']}")
    else:
        comprobar("si el motor falla y no hay Tesseract, avisa con un mensaje claro",
                  f"El motor de OCR ({esperado}) ha fallado" in informe, (linea_res or [informe[:120]])[0][:140])
    sys.exit(0 if all(r[1] for r in resultados) else 1)

comprobar("Comprobar el OCR desde el hilo de la ventana", "RESULTADO: correcto" in informe,
          (linea_res or [informe[:200]])[0][:160])
comprobar("lee el motor del sistema, no Tesseract", llamadas_tess_app["n"] == 0,
          f"llamadas de la app a Tesseract: {llamadas_tess_app['n']}")
if plataforma == "win":
    comprobar("las llamadas a WinRT van por el hilo MTA propio", tesseract_comun.CONTADOR["hilos"] <= {"ocr-windows_0"},
              f"hilos usados: {sorted(tesseract_comun.CONTADOR['hilos'])}")
    comprobar("respeta el tamaño máximo de imagen de Windows (2600 px)", tesseract_comun.CONTADOR["max_lado"] <= 2600,
              f"lado mayor enviado: {tesseract_comun.CONTADOR['max_lado']} px")
else:
    import Vision
    comprobar("usa las cajas por palabra de Vision (boundingBoxForRange)", Vision.ESTADISTICAS["cajas_por_rango"] > 0,
              f"{Vision.ESTADISTICAS['cajas_por_rango']} cajas")

# 3. desde varios hilos a la vez (análisis + precarga), como en la app
errores = []
def trabajo():
    try:
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (1200, 200), "white")
        ImageDraw.Draw(img).text((30, 70), "DNI 12345678Z", fill="black", font=diagnostico._fuente(48))
        ocr.reconocer(img)
    except Exception as e:  # noqa: BLE001
        errores.append(repr(e))
hilos = [threading.Thread(target=trabajo) for _ in range(3)]
[h.start() for h in hilos]; [h.join() for h in hilos]
comprobar("varios hilos a la vez", not errores, "; ".join(errores)[:160])

# 4. autoprueba completa: documentos escaneados, PDF con imagen incrustada y Word con imagen
from anonimizador import autoprueba  # noqa: E402
lineas = []
ok = autoprueba.ejecutar(salida=lineas.append)
for l in lineas:
    if "[MAL]" in l or "Motor" in l or "escaneado" in l or "trampas" in l:
        print("      " + l)
comprobar("autoprueba completa con este motor", ok, lineas[-1])

# 5. coordenadas: las cajas devueltas por el motor coinciden con las de Tesseract sobre la misma imagen
from PIL import Image, ImageDraw  # noqa: E402
img = Image.new("RGB", (3400, 900), "white")   # mayor que 2600 px: obliga a reducir y re-escalar en Windows
ImageDraw.Draw(img).text((200, 400), "Juan García López DNI 12345678Z", fill="black", font=diagnostico._fuente(90))
motor_cajas = {p.texto: (p.x0, p.y0, p.x1, p.y1) for l in ocr.reconocer(img) for p in l}
real = {t: (x, y, x + w, y + h) for linea in tesseract_comun.leer(img) for t, x, y, w, h in linea}
def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy; u = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - inter
    return inter / u if u else 0
comunes = [t for t in real if t in motor_cajas]
media = sum(iou(real[t], motor_cajas[t]) for t in comunes) / max(1, len(comunes))
comprobar("las cajas caen sobre el texto (solapamiento medio)", media > 0.6 and comunes,
          f"{len(comunes)} palabras · solapamiento {media:.2f}")

print(json.dumps({"plataforma": plataforma, "correcto": all(r[1] for r in resultados)}))
sys.exit(0 if all(r[1] for r in resultados) else 1)
