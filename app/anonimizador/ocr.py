"""Reconocimiento óptico de caracteres (OCR), siempre local y sin conexión.

* macOS: motor Vision de Apple.
* Windows: motor OCR integrado en Windows 10/11 (Windows.Media.Ocr).
* En ambos casos, si falla, se recurre a Tesseract cuando está disponible."""

import io
import os
import re
import sys
import threading
from dataclasses import dataclass
from typing import List, Optional, Tuple

lazy from PIL import Image


@dataclass
class PalabraOCR:
    texto: str
    x0: float
    y0: float
    x1: float
    y1: float


Linea = List[PalabraOCR]

_CACHE_MOTOR: dict = {}


def motor_disponible() -> str:
    if "motor" in _CACHE_MOTOR:
        return _CACHE_MOTOR["motor"]
    motor = ""
    if sys.platform == "darwin":
        try:
            import Vision  # noqa: F401
            motor = "Apple Vision"
        except Exception:
            pass
    elif sys.platform == "win32":
        try:
            if _motor_windows() is not None:
                motor = "OCR de Windows"
        except Exception:
            pass
    if not motor and _tesseract_disponible():
        motor = "Tesseract"
    _CACHE_MOTOR["motor"] = motor
    return motor


def reconocer(imagen: Image.Image) -> List[Linea]:
    """Devuelve líneas de palabras con cajas en píxeles (origen arriba a la izquierda)."""
    motor = motor_disponible()
    principal = {"Apple Vision": _vision, "OCR de Windows": _windows}.get(motor)
    if principal is not None:
        try:
            return principal(imagen)
        except Exception as e:  # se intenta Tesseract por si estuviera instalado
            if _tesseract_disponible():
                return _tesseract(imagen)
            raise RuntimeError(f"El motor de OCR ({motor}) ha fallado: {e}") from e
    if motor == "Tesseract":
        return _tesseract(imagen)
    raise RuntimeError("No hay ningún motor de OCR disponible en este equipo.")


# ---------------------------------------------------------------- Windows

_EJECUTOR_WINRT = None
_CERROJO_WINRT = threading.Lock()


def _iniciar_com() -> None:
    """Inicializa el hilo del OCR de Windows como apartamento multihilo (MTA)."""
    from winrt.runtime import ApartmentType, init_apartment  # type: ignore
    init_apartment(ApartmentType.MULTI_THREADED)


def _en_hilo_winrt(funcion, *args):
    """Ejecuta una llamada a WinRT en un hilo propio con COM en modo MTA.

    La espera síncrona de WinRT (get) no se puede hacer desde un hilo STA, y Qt
    configura así el hilo de la ventana. Por eso todo el OCR de Windows pasa por
    este hilo, lo pida quien lo pida (ventana, análisis, precarga o autoprueba)."""
    global _EJECUTOR_WINRT
    with _CERROJO_WINRT:
        if _EJECUTOR_WINRT is None:
            # Del submódulo, no de concurrent.futures: en Python 3.15 ese paquete exporta la clase
            # con "lazy from", y con PySide6 cargado (que sustituye el importador) llegaría sin resolver.
            from concurrent.futures.thread import ThreadPoolExecutor
            _EJECUTOR_WINRT = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ocr-windows",
                                                 initializer=_iniciar_com)
    return _EJECUTOR_WINRT.submit(funcion, *args).result()


def _crear_motor_windows():
    """Motor OCR de Windows en español si está instalado; si no, el del idioma del usuario."""
    from winrt.windows.globalization import Language  # type: ignore
    from winrt.windows.media.ocr import OcrEngine  # type: ignore
    for etiqueta in ("es-ES", "es"):
        try:
            idioma = Language(etiqueta)
            if OcrEngine.is_language_supported(idioma):
                motor = OcrEngine.try_create_from_language(idioma)
                if motor is not None:
                    return motor
        except Exception:
            continue
    return OcrEngine.try_create_from_user_profile_languages()


def _motor_windows():
    return _en_hilo_winrt(_crear_motor_windows)


def idioma_ocr_windows() -> str:
    """Idioma con el que lee el OCR de Windows (p. ej. "es-ES"); vacío si no hay motor."""
    def leer():
        motor = _crear_motor_windows()
        return motor.recognizer_language.language_tag if motor is not None else ""
    try:
        return _en_hilo_winrt(leer) or ""
    except Exception:
        return ""


def _windows(imagen: Image.Image) -> List[Linea]:
    return _en_hilo_winrt(_windows_en_hilo, imagen)


def _windows_en_hilo(imagen: Image.Image) -> List[Linea]:
    from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap  # type: ignore
    from winrt.windows.media.ocr import OcrEngine  # type: ignore

    motor = _crear_motor_windows()
    if motor is None:
        raise RuntimeError("Windows no tiene ningún idioma de OCR instalado")
    try:
        maximo = int(OcrEngine.max_image_dimension)
    except Exception:
        maximo = 2600
    img = imagen.convert("RGBA")
    factor = min(1.0, maximo / float(max(img.size)))
    if factor < 1.0:
        img = img.resize((max(1, int(img.width * factor)), max(1, int(img.height * factor))), Image.LANCZOS)
    mapa = SoftwareBitmap.create_copy_from_buffer(img.tobytes(), BitmapPixelFormat.RGBA8,
                                                  img.width, img.height, BitmapAlphaMode.STRAIGHT)
    resultado = motor.recognize_async(mapa).get()   # espera síncrona: este hilo es MTA
    lineas: List[Linea] = []
    for linea in resultado.lines:
        palabras: Linea = []
        for w in linea.words:
            r = w.bounding_rect
            palabras.append(PalabraOCR(w.text, r.x / factor, r.y / factor,
                                       (r.x + r.width) / factor, (r.y + r.height) / factor))
        if palabras:
            lineas.append(palabras)
    return _ordenar(lineas)


# ---------------------------------------------------------------- Apple Vision

def _vision(imagen: Image.Image) -> List[Linea]:
    import objc  # type: ignore
    with objc.autorelease_pool():
        return _vision_interno(imagen)


def _nueva_peticion(Vision, idiomas: bool):
    peticion = Vision.VNRecognizeTextRequest.alloc().init()
    peticion.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    peticion.setUsesLanguageCorrection_(True)
    if idiomas:
        try:
            peticion.setRecognitionLanguages_(["es-ES", "en-US"])
        except Exception:
            pass
    return peticion


def _vision_interno(imagen: Image.Image) -> List[Linea]:
    import tempfile

    import Vision  # type: ignore
    from Foundation import NSURL, NSData, NSDictionary  # type: ignore

    ancho, alto = imagen.size
    buf = io.BytesIO()
    imagen.convert("RGB").save(buf, format="PNG")
    datos = buf.getvalue()
    nsdata = NSData.dataWithBytes_length_(datos, len(datos))

    # Varias formas de entregar la imagen a Vision: si una falla, se prueba la siguiente.
    temporal = None

    def por_datos():
        return Vision.VNImageRequestHandler.alloc().initWithData_options_(nsdata, None)

    def por_datos_dict():
        return Vision.VNImageRequestHandler.alloc().initWithData_options_(nsdata, NSDictionary.dictionary())

    def por_archivo():
        nonlocal temporal
        if temporal is not None:
            return Vision.VNImageRequestHandler.alloc().initWithURL_options_(NSURL.fileURLWithPath_(temporal), NSDictionary.dictionary())
        fd, temporal = tempfile.mkstemp(suffix=".png")
        with os.fdopen(fd, "wb") as f:
            f.write(datos)
        url = NSURL.fileURLWithPath_(temporal)
        return Vision.VNImageRequestHandler.alloc().initWithURL_options_(url, NSDictionary.dictionary())

    peticion = None
    ultimo_error: Optional[BaseException] = None
    try:
        for crear in (por_datos, por_datos_dict, por_archivo):
            for idiomas in (True, False):
                try:
                    handler = crear()
                    p = _nueva_peticion(Vision, idiomas)
                    resultado = handler.performRequests_error_([p], None)
                    ok = resultado[0] if isinstance(resultado, tuple) else resultado
                    if ok:
                        peticion = p
                        break
                    ultimo_error = RuntimeError(str(resultado[1]) if isinstance(resultado, tuple) else "sin detalle")
                except Exception as e:  # noqa: BLE001
                    ultimo_error = e
            if peticion is not None:
                break
    finally:
        if temporal:
            try:
                os.remove(temporal)
            except OSError:
                pass
    if peticion is None:
        raise RuntimeError(f"Vision no pudo procesar la imagen ({ultimo_error})")

    def a_pixeles(bb) -> Tuple[float, float, float, float]:
        x0 = bb.origin.x * ancho
        x1 = (bb.origin.x + bb.size.width) * ancho
        y1 = (1.0 - bb.origin.y) * alto
        y0 = (1.0 - bb.origin.y - bb.size.height) * alto
        return x0, y0, x1, y1

    lineas: List[Linea] = []
    for obs in (peticion.results() or []):
        candidatos = obs.topCandidates_(1)
        if not candidatos:
            continue
        cand = candidatos[0]
        cadena = str(cand.string())
        lx0, ly0, lx1, ly1 = a_pixeles(obs.boundingBox())
        n = max(1, len(cadena))
        palabras: Linea = []
        for m in re.finditer(r"\S+", cadena):
            caja = None
            try:
                r = cand.boundingBoxForRange_error_((m.start(), m.end() - m.start()), None)
                rect_obs = r[0] if isinstance(r, tuple) else r
                if rect_obs is not None:
                    caja = a_pixeles(rect_obs.boundingBox())
                    # algunas versiones devuelven la caja de toda la línea
                    if (caja[2] - caja[0]) > 0.95 * (lx1 - lx0) and (m.end() - m.start()) < 0.8 * n:
                        caja = None
            except Exception:
                caja = None
            if caja is None:
                w = lx1 - lx0
                caja = (lx0 + w * m.start() / n, ly0, lx0 + w * m.end() / n, ly1)
            palabras.append(PalabraOCR(m.group(), *caja))
        if palabras:
            lineas.append(palabras)
    return _ordenar(lineas)


# ---------------------------------------------------------------- Tesseract

def _ruta_tesseract() -> Optional[str]:
    """Busca tesseract: junto al programa, en la variable TESSERACT_CMD o en su ruta habitual."""
    import shutil
    candidatos = [os.environ.get("TESSERACT_CMD", "")]
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(sys.argv[0] or "."))
    exe = "tesseract.exe" if sys.platform == "win32" else "tesseract"
    candidatos += [os.path.join(base, "tesseract", exe),
                   os.path.join(os.path.dirname(sys.executable), "tesseract", exe)]
    if sys.platform == "win32":
        for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            raiz = os.environ.get(var)
            if raiz:
                candidatos.append(os.path.join(raiz, "Tesseract-OCR", exe))
                candidatos.append(os.path.join(raiz, "Programs", "Tesseract-OCR", exe))
    for c in candidatos:
        if c and os.path.isfile(c):
            return c
    return shutil.which("tesseract")


def _tesseract_disponible() -> bool:
    if "tess" in _CACHE_MOTOR:
        return _CACHE_MOTOR["tess"]
    ok = False
    try:
        import pytesseract
        ruta = _ruta_tesseract()
        if ruta:
            pytesseract.pytesseract.tesseract_cmd = ruta
            pytesseract.get_tesseract_version()
            ok = True
    except Exception:
        ok = False
    _CACHE_MOTOR["tess"] = ok
    return ok


def _tesseract(imagen: Image.Image) -> List[Linea]:
    import pytesseract
    ruta = _ruta_tesseract()
    if ruta:
        pytesseract.pytesseract.tesseract_cmd = ruta

    idiomas = "spa+eng"
    try:
        disponibles = set(pytesseract.get_languages(config=""))
        idiomas = "+".join(i for i in ("spa", "eng") if i in disponibles) or "eng"
    except Exception:
        pass
    datos = pytesseract.image_to_data(imagen.convert("RGB"), lang=idiomas, config="--psm 3",
                                      output_type=pytesseract.Output.DICT)
    agrupadas = {}
    orden = []
    for i, txt in enumerate(datos["text"]):
        txt = (txt or "").strip()
        if not txt:
            continue
        clave = (datos["block_num"][i], datos["par_num"][i], datos["line_num"][i])
        if clave not in agrupadas:
            agrupadas[clave] = []
            orden.append(clave)
        x, y, w, h = datos["left"][i], datos["top"][i], datos["width"][i], datos["height"][i]
        agrupadas[clave].append(PalabraOCR(txt, x, y, x + w, y + h))
    return [agrupadas[k] for k in orden]


def _ordenar(lineas: List[Linea]) -> List[Linea]:
    """Orden de lectura aproximado: de arriba abajo y de izquierda a derecha."""
    def clave(linea: Linea):
        y = min(p.y0 for p in linea)
        h = max(p.y1 for p in linea) - y
        return (round(y / max(h * 0.6, 1.0)), min(p.x0 for p in linea))
    return sorted(lineas, key=clave)
