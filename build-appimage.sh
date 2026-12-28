#!/usr/bin/env bash
# Bygger MSI-RGB-Control.AppImage från källkoden i denna mapp.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
PY=.venv/bin/python
rm -rf build dist AppDir
$PY -m PyInstaller --noconfirm --clean --onedir --name msi-rgb-control \
  --add-data "vendor:vendor" \
  --add-data "msi-rgb-control.svg:." \
  --hidden-import ctypes --hidden-import ctypes.util --hidden-import pwd \
  --hidden-import random --hidden-import argparse \
  --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets \
  --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick --exclude-module PySide6.Qt3DCore \
  --exclude-module PySide6.QtMultimedia --exclude-module PySide6.QtCharts --exclude-module tkinter \
  main.py

# libhidapi-hidraw följer med så att appen inte kräver att paketet hidapi är installerat.
HIDLIB=$(ldconfig -p | awk '/libhidapi-hidraw\.so\.0 /{print $NF; exit}' || true)
if [ -n "$HIDLIB" ]; then
  cp -L "$HIDLIB" dist/msi-rgb-control/_internal/
fi

mkdir -p AppDir/usr
cp -r dist/msi-rgb-control AppDir/usr/msi-rgb-control
cp msi-rgb-control.svg AppDir/msi-rgb-control.svg
cp msi-rgb-control.svg AppDir/.DirIcon
cat > AppDir/msi-rgb-control.desktop <<'DESK'
[Desktop Entry]
Type=Application
Name=MSI RGB-styrning
Comment=Styr RGB-belysningen på MSI-laptopen
Exec=msi-rgb-control
Icon=msi-rgb-control
Terminal=false
Categories=Settings;HardwareSettings;
DESK
cat > AppDir/AppRun <<'RUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
export LD_LIBRARY_PATH="$HERE/usr/msi-rgb-control/_internal:${LD_LIBRARY_PATH:-}"
exec "$HERE/usr/msi-rgb-control/msi-rgb-control" "$@"
RUN
chmod +x AppDir/AppRun
ARCH=x86_64 ./tools/appimagetool --no-appstream AppDir MSI-RGB-Control.AppImage
ls -la MSI-RGB-Control.AppImage
