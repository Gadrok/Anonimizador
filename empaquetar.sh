#!/bin/bash
# Genera los dos paquetes de entrega a partir de este repositorio:
#   paquetes/Anonimizador-<versión>-macOS.zip
#   paquetes/Anonimizador-<versión>-Windows.zip
# Uso (en Mac o Linux):  bash empaquetar.sh
# Autor: Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena.
set -euo pipefail
cd "$(dirname "$0")"
RAIZ="$(pwd)"
VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' app/anonimizador/__init__.py)"
[ -n "$VERSION" ] || { echo "No encuentro la versión en app/anonimizador/__init__.py"; exit 1; }
SALIDA="$RAIZ/paquetes"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$SALIDA"

# Archivos comunes del proyecto (código, pruebas y compilación)
COMUNES=(.python-version anonimizador.spec app pyproject.toml requirements-build.txt tests)

copiar() {  # copiar destino archivos...
    local destino="$1"; shift
    mkdir -p "$destino"
    for f in "$@"; do cp -R "$RAIZ/$f" "$destino/"; done
    find "$destino" -name __pycache__ -prune -exec rm -rf {} +
    find "$destino" \( -name .DS_Store -o -name resultado_actual.json \) -delete
}

# ---------------- macOS ----------------
MAC="$TMP/Anonimizador-$VERSION-macOS"
PROY_MAC=("${COMUNES[@]}" LEEME.txt firma requirements-macos.lock requirements.txt)
copiar "$MAC/Proyecto (código fuente)" "${PROY_MAC[@]}"
mkdir -p "$MAC/Proyecto (código fuente)/instalador"
cp instalador/compilar.sh instalador/instalador.applescript "$MAC/Proyecto (código fuente)/instalador/"
cp -R "macos/Instalar Anonimizador.app" "$MAC/"
cp -R "$MAC/Proyecto (código fuente)" "$MAC/Instalar Anonimizador.app/Contents/Resources/proyecto"
cp LEEME.txt "$MAC/LEEME.txt"
chmod +x "$MAC/Instalar Anonimizador.app/Contents/MacOS/instalar"
# la versión del instalador sigue a la de la app
sed -i.bak "s#\(CFBundle[A-Za-z]*Version</key><string>\)[^<]*#\1$VERSION#" "$MAC/Instalar Anonimizador.app/Contents/Info.plist"
rm -f "$MAC/Instalar Anonimizador.app/Contents/Info.plist.bak"

# ---------------- Windows ----------------
WIN="$TMP/Anonimizador-$VERSION-Windows"
copiar "$WIN" "${COMUNES[@]}" instalar.ps1 "Instalar Anonimizador.cmd" LEEME-WINDOWS.txt VERIFICACION.txt \
    requirements-windows.lock requirements-windows.txt
mkdir -p "$WIN/instalador" && cp instalador/instalador.ico "$WIN/instalador/"
rm -f "$WIN/app/anonimizador/recursos/Anonimizador.icns"   # icono solo de Mac

# ---------------- ZIP ----------------
for carpeta in "$MAC" "$WIN"; do
    nombre="$(basename "$carpeta")"
    rm -f "$SALIDA/$nombre.zip"
    (cd "$TMP" && zip -qrX "$SALIDA/$nombre.zip" "$nombre")
    echo "Creado paquetes/$nombre.zip"
done
