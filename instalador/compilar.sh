#!/bin/bash
# Compila e instala el Anonimizador. Lo lanza la ventana del instalador en segundo plano
# (no hace falta abrir Terminal). Informa del progreso en .instalacion/estado.txt con líneas:
#   PASO|<porcentaje>|100|<mensaje>      FIN|OK|<ruta app>|<ruta dmg>      FIN|ERROR|<mensaje>
# Registro detallado: ~/Library/Logs/Anonimizador-instalador.log

set -Eeuo pipefail
export LANG=es_ES.UTF-8
# (las variables ANONIMIZADOR_PRUEBA_* solo se usan en las pruebas automáticas del instalador)
export PATH="${ANONIMIZADOR_PRUEBA_PATH:+$ANONIMIZADOR_PRUEBA_PATH:}/usr/bin:/bin:/usr/sbin:/sbin"

PROY="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROY"
UV_VERSION="0.13.10"
HERR="$PROY/.herramientas"
ESTADO_DIR="$PROY/.instalacion"
ESTADO="$ESTADO_DIR/estado.txt"
LOG="$HOME/Library/Logs/Anonimizador-instalador.log"
VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' app/anonimizador/__init__.py)"
PY_VERSION="$(tr -d '[:space:]' < .python-version)"

mkdir -p "$ESTADO_DIR" "$HOME/Library/Logs" "$HERR"
: > "$ESTADO"
[ -f "$LOG" ] && mv -f "$LOG" "${LOG%.log}.anterior.log"
exec >>"$LOG" 2>&1

PASO_ACTUAL="preparación"
paso() { PASO_ACTUAL="$2"; echo "PASO|$1|100|$2" >> "$ESTADO"; echo; echo "=== [$(date '+%H:%M:%S')] $2"; }

# --- instalación atómica: si algo falla, se restaura la versión anterior
DESTINO=""; ANTERIOR=""; NUEVA=""; COLOCADA=""
restaurar() {
    if [ -n "$NUEVA" ] && [ -d "$NUEVA" ]; then rm -rf "$NUEVA"; fi
    if [ -n "$ANTERIOR" ] && [ -d "$ANTERIOR" ]; then
        rm -rf "$DESTINO"
        mv "$ANTERIOR" "$DESTINO" && echo "Restaurada la versión anterior en $DESTINO"
    elif [ -n "$COLOCADA" ] && [ -n "$DESTINO" ] && [ -d "$DESTINO" ]; then
        rm -rf "$DESTINO" && echo "Retirada la instalación incompleta de $DESTINO"
    fi
}
error() {
    local codigo=$?
    trap - ERR TERM INT
    echo "ERROR (código $codigo) durante: $PASO_ACTUAL"
    restaurar
    echo "FIN|ERROR|Ha fallado el paso \"$PASO_ACTUAL\". No se ha cambiado nada en tu Mac." >> "$ESTADO"
    exit 1
}
cancelado() {
    trap - ERR TERM INT
    echo "Instalación cancelada por el usuario durante: $PASO_ACTUAL"
    restaurar
    echo "FIN|ERROR|Instalación cancelada. No se ha cambiado nada en tu Mac." >> "$ESTADO"
    exit 2
}
trap error ERR
trap cancelado TERM INT

echo "Anonimizador $VERSION · instalación iniciada el $(date '+%d/%m/%Y %H:%M:%S')"
echo "Proyecto: $PROY"
sw_vers || true
echo "Arquitectura: $(uname -m)"

# ------------------------------------------------------------------ 1. comprobaciones
paso 2 "Comprobando el Mac"
MACOS_MAYOR="$(sw_vers -productVersion | cut -d. -f1)"
if [ "$MACOS_MAYOR" -lt 14 ]; then
    echo "FIN|ERROR|Hace falta macOS 14 o posterior (tienes $(sw_vers -productVersion))." >> "$ESTADO"; exit 1
fi
LIBRE_MB=$(df -m "$PROY" | awk 'NR==2 {print $4}')
if [ "${LIBRE_MB:-0}" -lt 3000 ]; then
    echo "FIN|ERROR|Hacen falta unos 3 GB libres en el disco (hay ${LIBRE_MB} MB)." >> "$ESTADO"; exit 1
fi
if ! /usr/bin/curl -sfI --max-time 20 https://pypi.org/simple/pip/ >/dev/null; then
    echo "FIN|ERROR|No hay conexión a internet. Hace falta solo durante la instalación." >> "$ESTADO"; exit 1
fi

# ------------------------------------------------------------------ 2. uv (gestor aislado)
case "$(uname -m)" in
    arm64) ESPERADO=e419bf07533bdbf48795fc793601c834dd79db57a8c49ce8e25cfe3a8639958d; UV_ARCH="aarch64-apple-darwin" ;;
    *) ESPERADO=153e03197588204c04fc4c81cc4bafbfa4280222a385e4ee36a87aeec0ae63b4; UV_ARCH="x86_64-apple-darwin" ;;
esac
UV="${ANONIMIZADOR_PRUEBA_UV:-$HERR/uv-$UV_VERSION/uv}"
if [ ! -x "$UV" ]; then
    paso 5 "Descargando uv $UV_VERSION"
    TMPD="$(mktemp -d)"
    BASE="https://github.com/astral-sh/uv/releases/download/$UV_VERSION/uv-$UV_ARCH.tar.gz"
    /usr/bin/curl -fsSL --retry 3 -o "$TMPD/uv.tar.gz" "$BASE"
    OBTENIDO="$(shasum -a 256 "$TMPD/uv.tar.gz" | awk '{print $1}')"
    if [ "$ESPERADO" != "$OBTENIDO" ]; then
        echo "Huella de uv incorrecta: $OBTENIDO (esperada $ESPERADO)"; false
    fi
    tar -xzf "$TMPD/uv.tar.gz" -C "$TMPD"
    mkdir -p "$HERR/uv-$UV_VERSION"
    mv "$TMPD/uv-$UV_ARCH/uv" "$UV"
    rm -rf "$TMPD"
fi
"$UV" --version

# Todo lo de uv queda dentro de la carpeta del proyecto
export UV_PYTHON_INSTALL_DIR="$HERR/python"
export UV_CACHE_DIR="$HERR/cache"
export UV_MANAGED_PYTHON=1
export UV_NO_CONFIG=1
unset VIRTUAL_ENV PYTHONHOME PYTHONPATH

# ------------------------------------------------------------------ 3. Python 3.15
paso 12 "Descargando Python $PY_VERSION aislado"
"$UV" python install --no-bin "$PY_VERSION"

paso 20 "Creando el entorno de la app"
if [ -x .venv/bin/python ] && ! .venv/bin/python -c "import sys; sys.exit(0 if sys.version.split()[0]=='$PY_VERSION' else 1)"; then
    rm -rf .venv
fi
[ -x .venv/bin/python ] || "$UV" venv --python "$PY_VERSION" .venv
.venv/bin/python -c "import sys; print('Python del entorno:', sys.version, sys.executable)"

# ------------------------------------------------------------------ 4. dependencias
paso 28 "Instalando componentes (PDF, OCR, Word, modelo de lenguaje)"
if [ -n "${ANONIMIZADOR_PRUEBA_LOCK:-}" ]; then
    "$UV" pip sync --python .venv/bin/python "$ANONIMIZADOR_PRUEBA_LOCK"
else
    "$UV" pip sync --python .venv/bin/python --require-hashes requirements-macos.lock
fi

# ------------------------------------------------------------------ 5. pruebas desde el código
paso 50 "Comprobando el código antes de compilar"
.venv/bin/python app/main.py --autoprueba

# ------------------------------------------------------------------ 6. compilación
paso 58 "Compilando la app (unos minutos)"
rm -rf build dist
.venv/bin/python -m PyInstaller --noconfirm --clean --distpath dist --workpath build anonimizador.spec
APP_NUEVA="$PROY/dist/Anonimizador.app"
[ -d "$APP_NUEVA" ]

# ------------------------------------------------------------------ 7. autoprueba de la app compilada
paso 78 "Autoprueba de la app compilada"
"$APP_NUEVA/Contents/MacOS/Anonimizador" --autoprueba "$PROY/build/autoprueba.txt"

# ------------------------------------------------------------------ 8. firma local
paso 84 "Firmando la app en este Mac"
xattr -cr "$APP_NUEVA"
codesign --force --deep --sign - --timestamp=none "$APP_NUEVA"
codesign --verify --deep --strict --verbose=2 "$APP_NUEVA"

if [ "${1:-}" = "--solo-compilar" ]; then
    du -sh "$APP_NUEVA"
    "$APP_NUEVA/Contents/MacOS/Anonimizador" --autoprueba "$PROY/build/autoprueba.txt"
    echo "FIN|OK|$APP_NUEVA|" >> "$ESTADO"
    exit 0
fi

# ------------------------------------------------------------------ 9. instalación en Aplicaciones
paso 88 "Instalando en Aplicaciones"
if [ -w /Applications ]; then CARPETA="/Applications"; else CARPETA="$HOME/Applications"; mkdir -p "$CARPETA"; fi
DESTINO="$CARPETA/Anonimizador.app"
# cierra la app si está abierta (versión nueva o la 1.2 anterior), sin tocar este instalador
# (patrones anclados: solo el ejecutable de la app, nunca otro proceso que mencione su ruta)
pkill -TERM -f '^[^ ]*/Anonimizador\.app/Contents/MacOS/Anonimizador( |$)' >/dev/null 2>&1 || true
pkill -TERM -f '^[^ ]*/(Python|python3?(\.[0-9]+)?) [^ ]*/Anonimizador\.app/Contents/Resources/app/main\.py' >/dev/null 2>&1 || true
sleep 1
NUEVA="$CARPETA/.Anonimizador.app.nueva"
rm -rf "$NUEVA"
ditto "$APP_NUEVA" "$NUEVA"
if [ -d "$DESTINO" ]; then
    ANTERIOR="$CARPETA/.Anonimizador.app.anterior"
    rm -rf "$ANTERIOR"
    mv "$DESTINO" "$ANTERIOR"
fi
mv "$NUEVA" "$DESTINO"; NUEVA=""; COLOCADA=1
# prueba final ya instalada: si falla, se restaura la anterior
"$DESTINO/Contents/MacOS/Anonimizador" --autoprueba
if [ -n "$ANTERIOR" ]; then rm -rf "$ANTERIOR"; ANTERIOR=""; fi
COLOCADA=""   # a partir de aquí la app nueva queda instalada aunque falle algo opcional
# (los ajustes viven en ~/Library/Preferences/com.anonimizador.Anonimizador.plist y no se tocan)

# ------------------------------------------------------------------ 10. Launchpad / Spotlight
paso 92 "Registrando la app en Launchpad y Spotlight"
LSREG="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
[ -x "$LSREG" ] && "$LSREG" -f "$DESTINO" || true
mdimport "$DESTINO" >/dev/null 2>&1 || true
touch "$DESTINO"

# ------------------------------------------------------------------ 11. imagen de disco (.dmg)
paso 95 "Creando la imagen de disco para reinstalar"
mkdir -p "$PROY/dmg"
DMG="$PROY/dmg/Anonimizador-$VERSION.dmg"
crear_dmg() {
    local stage
    stage="$(mktemp -d)/Anonimizador $VERSION"
    mkdir -p "$stage" || return 1
    ditto "$DESTINO" "$stage/Anonimizador.app" || return 1
    ln -s /Applications "$stage/Aplicaciones" || return 1
    cp "$PROY/LEEME.txt" "$stage/LEEME.txt" 2>/dev/null
    rm -f "$DMG"
    hdiutil create -volname "Anonimizador $VERSION" -srcfolder "$stage" -fs HFS+ -format UDZO -ov "$DMG" || return 1
    rm -rf "$(dirname "$stage")"
}
trap - ERR
if ! crear_dmg; then
    echo "AVISO: la app está instalada, pero no se ha podido crear la imagen de disco."
    DMG=""
fi

echo "Instalación terminada: $DESTINO · ${DMG:-sin imagen de disco}"
echo "FIN|OK|$DESTINO|$DMG" >> "$ESTADO"
trap - TERM INT
