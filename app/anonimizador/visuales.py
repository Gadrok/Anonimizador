"""Localización de zonas en píxeles. Nunca se guarda el contenido del QR ni de los rostros."""
import io
import re
import sys

from .detector import Hallazgo


def _caras_windows(imagen):
    from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.faceanalysis import FaceDetector

    gris = imagen.convert("L")
    mapa = SoftwareBitmap.create_copy_from_buffer(gris.tobytes(), BitmapPixelFormat.GRAY8,
                                                  gris.width, gris.height, BitmapAlphaMode.IGNORE)
    detector = FaceDetector.create_async().get()
    return [(b.x, b.y, b.x + b.width, b.y + b.height)
            for cara in detector.detect_faces_async(mapa).get() for b in [cara.face_box]]


def _caras(imagen):
    if sys.platform == "win32":
        from .ocr import _en_hilo_winrt
        return _en_hilo_winrt(_caras_windows, imagen)
    if sys.platform == "darwin":
        import Vision
        import objc
        from Foundation import NSData
        with objc.autorelease_pool():
            buf = io.BytesIO()
            imagen.save(buf, "PNG")
            datos = NSData.dataWithBytes_length_(buf.getvalue(), buf.tell())
            motor = Vision.VNImageRequestHandler.alloc().initWithData_options_(datos, None)
            peticion = Vision.VNDetectFaceRectanglesRequest.alloc().init()
            ok, error = motor.performRequests_error_([peticion], None)
            if not ok:
                raise RuntimeError(f"No se pudo buscar rostros ({error})")
            w, h = imagen.size
            return [(x*w, (1-y-b)*h, (x+a)*w, (1-y)*h) for cara in peticion.results()
                    for (x, y), (a, b) in [cara.boundingBox()]]
    raise RuntimeError("La detección de rostros requiere macOS o Windows.")


def explorar(pag, img, categorias, escala=1):
    """Las cajas usan las mismas coordenadas y el mismo giro que las palabras."""
    cajas = pag.extra.setdefault("cajas", {})
    hallazgos = pag.extra.setdefault("visuales", [])

    def zona(cat, nombre, caja, margen=0):
        x, y, a, b = caja
        texto = f"{nombre} {len(cajas)+1} (parte {pag.indice+1})"
        cajas[texto] = (max(0, x-margen)/escala, max(0, y-margen)/escala,
                        min(img.width, a+margen)/escala, min(img.height, b+margen)/escala)
        hallazgos.append(Hallazgo(-1, -1, cat, texto))

    if "csv" in categorias:
        import zxingcpp
        for codigo in zxingcpp.read_barcodes(img, formats=zxingcpp.BarcodeFormat.QRCode):
            pos = codigo.position
            puntos = (pos.top_left, pos.top_right, pos.bottom_left, pos.bottom_right)
            zona("csv", "QR", (min(p.x for p in puntos), min(p.y for p in puntos),
                               max(p.x for p in puntos), max(p.y for p in puntos)), 5)
    if "cara" in categorias:
        for x, y, a, b in _caras(img):
            zona("cara", "Rostro", (x, y, a, b), (a-x)*0.25)
    if "firma" in categorias:
        for m in re.finditer(r"(?i)\b(?:fdo\.?|firma(?:do)?|sello)\b", pag.texto):
            u = next((u for u in pag.unidades if u.ini <= m.start() < u.fin), None)
            if u:
                x, y = u.rect[0]*escala, u.rect[1]*escala
                zona("firma", "Posible firma", (x-img.width*.08, y-img.height*.09,
                                                x+img.width*.32, y+img.height*.05))
        # Tinta de color concentrada en un área pequeña.
        import numpy as np
        muestra = img.copy()
        muestra.thumbnail((700, 700))
        rgb = np.asarray(muestra.convert("RGB"))
        yy, xx = np.where(np.ptp(rgb, axis=2) > 65)
        if len(xx) > 60 and np.ptp(xx) < muestra.width*.6 and np.ptp(yy) < muestra.height*.5:
            fx, fy = img.width/muestra.width, img.height/muestra.height
            zona("firma", "Posible sello", (min(xx)*fx, min(yy)*fy, max(xx)*fx, max(yy)*fy), 10)
