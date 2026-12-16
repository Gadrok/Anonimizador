import io, os, sys
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import tesseract_comun
from Foundation import NSDictionary
VNRequestTextRecognitionLevelAccurate = 0
VNRequestTextRecognitionLevelFast = 1
ESTADISTICAS = {"cajas_por_rango": 0}
class CGPoint:
    def __init__(s, x, y): s.x, s.y = x, y
class CGSize:
    def __init__(s, w, h): s.width, s.height = w, h
class CGRect:
    def __init__(s, x, y, w, h): s.origin, s.size = CGPoint(x, y), CGSize(w, h)
def _norm(x0, y0, x1, y1, W, H):   # Vision: coordenadas normalizadas con origen ABAJO a la izquierda
    return CGRect(x0 / W, 1 - y1 / H, (x1 - x0) / W, (y1 - y0) / H)
class VNRectangleObservation:
    def __init__(s, r): s._r = r
    def boundingBox(s): return s._r
class VNRecognizedText:
    def __init__(s, palabras, W, H):
        s._p, s._W, s._H = palabras, W, H
        s._s = " ".join(p[0] for p in palabras)
    def string(s): return s._s
    def boundingBoxForRange_error_(s, rango, error):
        loc, n = rango
        pos, sel = 0, []
        for t, x, y, w, h in s._p:
            if pos < loc + n and loc < pos + len(t):
                sel.append((x, y, x + w, y + h))
            pos += len(t) + 1
        if not sel:
            return None, "rango vacío"
        ESTADISTICAS["cajas_por_rango"] += 1
        x0 = min(a[0] for a in sel); y0 = min(a[1] for a in sel); x1 = max(a[2] for a in sel); y1 = max(a[3] for a in sel)
        return VNRectangleObservation(_norm(x0, y0, x1, y1, s._W, s._H)), None
class VNRecognizedTextObservation:
    def __init__(s, palabras, W, H):
        s._c = VNRecognizedText(palabras, W, H)
        x0 = min(p[1] for p in palabras); y0 = min(p[2] for p in palabras)
        x1 = max(p[1] + p[3] for p in palabras); y1 = max(p[2] + p[4] for p in palabras)
        s._r = _norm(x0, y0, x1, y1, W, H)
    def topCandidates_(s, n): return [s._c][:n]
    def boundingBox(s): return s._r
class VNRecognizeTextRequest:
    @classmethod
    def alloc(cls): return cls()
    def init(s):
        s._res, s.nivel, s.idiomas = [], None, None
        return s
    def setRecognitionLevel_(s, v): s.nivel = v
    def setUsesLanguageCorrection_(s, v): pass
    def setRecognitionLanguages_(s, v): s.idiomas = list(v)
    def setAutomaticallyDetectsLanguage_(s, v): pass
    def results(s): return s._res
class VNImageRequestHandler:
    @classmethod
    def alloc(cls): return cls()
    def initWithData_options_(s, data, options):
        if isinstance(options, dict) and not isinstance(options, NSDictionary):
            raise RuntimeError("NSInvalidArgumentException - key does not exist")
        s._img = Image.open(io.BytesIO(data.b)); s._img.load()
        return s
    def initWithURL_options_(s, url, options):
        s._img = Image.open(url.p); s._img.load()
        return s
    def performRequests_error_(s, peticiones, error):
        if os.environ.get("SIM_OCR_FALLA") == "1":
            return False, "fallo simulado de Vision"
        W, H = s._img.size
        for p in peticiones:
            p._res = [VNRecognizedTextObservation(l, W, H) for l in tesseract_comun.leer(s._img)]
        return True, None
