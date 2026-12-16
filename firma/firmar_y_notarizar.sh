#!/bin/bash
# OPCIONAL. Firma con "Developer ID Application" y notariza la app y el .dmg.
# El instalador NO ejecuta este script. Requiere Xcode o sus herramientas de línea de comandos.
# Uso: IDENTIDAD="Developer ID Application: Nombre (EQUIPO)" APPLE_ID=correo TEAM_ID=EQUIPO \
#      CONTRASENA_APP=xxxx-xxxx-xxxx-xxxx bash firma/firmar_y_notarizar.sh
set -euo pipefail
cd "$(dirname "$0")/.."
: "${IDENTIDAD:?Falta IDENTIDAD}" "${APPLE_ID:?Falta APPLE_ID}" "${TEAM_ID:?Falta TEAM_ID}" "${CONTRASENA_APP:?Falta CONTRASENA_APP}"
APP="dist/Anonimizador.app"
VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' app/anonimizador/__init__.py)"

codesign --force --deep --options runtime --timestamp --entitlements firma/entitlements.plist --sign "$IDENTIDAD" "$APP"
codesign --verify --deep --strict --verbose=2 "$APP"

ditto -c -k --keepParent "$APP" /tmp/Anonimizador-notarizar.zip
xcrun notarytool submit /tmp/Anonimizador-notarizar.zip --apple-id "$APPLE_ID" --team-id "$TEAM_ID" --password "$CONTRASENA_APP" --wait
xcrun stapler staple "$APP"

mkdir -p dmg; DMG="dmg/Anonimizador-$VERSION.dmg"; STAGE="$(mktemp -d)/Anonimizador $VERSION"
mkdir -p "$STAGE"; ditto "$APP" "$STAGE/Anonimizador.app"; ln -s /Applications "$STAGE/Aplicaciones"
hdiutil create -volname "Anonimizador $VERSION" -srcfolder "$STAGE" -fs HFS+ -format UDZO -ov "$DMG"
codesign --force --timestamp --sign "$IDENTIDAD" "$DMG"
xcrun notarytool submit "$DMG" --apple-id "$APPLE_ID" --team-id "$TEAM_ID" --password "$CONTRASENA_APP" --wait
xcrun stapler staple "$DMG"
spctl --assess --type open --context context:primary-signature -v "$DMG" || true
echo "Firmado y notarizado: $APP y $DMG"
