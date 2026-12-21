#!/bin/bash
# El Editor de Scripts: prepara la carpeta del proyecto y abre la ventana de instalación.
# No hace falta Terminal: todo se ejecuta en segundo plano y el progreso se ve en una ventana.
set -eu
export PATH="/usr/bin:/bin:/usr/sbin:/sbin"
RES="$(cd "$(dirname "$0")/.." && pwd)"
BASE="$HOME/Library/Application Support/Anonimizador"
PROY="$BASE/proyecto"
LOG="$HOME/Library/Logs/Anonimizador-instalador.log"
mkdir -p "$PROY" "$HOME/Library/Logs" "$BASE/instalador"

aviso() {
    /usr/bin/osascript -e "display alert \"No se ha podido iniciar la instalación\" message \"$1\" as critical" >/dev/null 2>&1
    exit 1
}

if [ "$(/usr/bin/sw_vers -productVersion | cut -d. -f1)" -lt 14 ]; then
    aviso "Hace falta macOS 14 o posterior."
fi
# Si ya hay una instalación en marcha, no se lanza otra
if /usr/bin/pgrep -f "Anonimizador/proyecto/instalador/compilar.sh" >/dev/null 2>&1; then
    aviso "Ya hay una instalación del Anonimizador en curso."
fi

# Copia el código nuevo conservando lo ya descargado (uv, Python, entorno) para no repetir descargas
test -f "$RES/app/main.py" || aviso "Falta el código del programa."
/usr/bin/ditto "$RES" "$PROY" || aviso "No se han podido copiar los archivos del proyecto."
VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$PROY/app/anonimizador/__init__.py")"

# Ventana de progreso: un applet de AppleScript compilado en este Mac (osacompile viene con macOS)
APPLET="$BASE/instalador/Instalar Anonimizador.app"
rm -rf "$APPLET"
sed -e "s|@@PROYECTO@@|$PROY|g" -e "s|@@LOG@@|$LOG|g" -e "s|@@VERSION@@|$VERSION|g" \
    "$PROY/instalador/instalador.applescript" > "$BASE/instalador/instalador.applescript"
/usr/bin/osacompile -o "$APPLET" "$BASE/instalador/instalador.applescript" >>"$LOG" 2>&1 \
    || aviso "No se ha podido preparar la ventana de instalación (osacompile)."
cp "$RES/instalador/Instalador.icns" "$APPLET/Contents/Resources/applet.icns"
PLIST="$APPLET/Contents/Info.plist"
/usr/bin/plutil -replace CFBundleShortVersionString -string "$VERSION" "$PLIST"
/usr/bin/plutil -replace CFBundleVersion -string "$VERSION" "$PLIST"
/usr/bin/plutil -replace NSHumanReadableCopyright -string "Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena" "$PLIST"
/usr/bin/codesign --force --deep --sign - "$APPLET" >/dev/null 2>&1
/usr/bin/codesign --verify --deep --strict "$APPLET"
if [ "${1:-}" = "--solo-ventana" ]; then exit 0; fi
/usr/bin/open "$APPLET" || aviso "No se ha podido abrir la ventana de instalación."
