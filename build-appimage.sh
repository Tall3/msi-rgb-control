#!/usr/bin/env bash
# Builds MSI-RGB-Control.AppImage (v2.12) from the source in this folder.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
PY=.venv/bin/python
APP_VERSION=$($PY -c "from version import APP_VERSION; print(APP_VERSION)")
echo "Building MSI RGB Control ${APP_VERSION}"
rm -rf build dist AppDir
$PY -m PyInstaller --noconfirm --clean --onedir --name msi-rgb-control \
  --add-data "vendor:vendor" \
  --add-data "msi-rgb-control.svg:." \
  --hidden-import ctypes --hidden-import ctypes.util --hidden-import pwd \
  --hidden-import random --hidden-import argparse --hidden-import version \
  --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets \
  --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick --exclude-module PySide6.Qt3DCore \
  --exclude-module PySide6.QtMultimedia --exclude-module PySide6.QtCharts --exclude-module tkinter \
  main.py

# libhidapi-hidraw is bundled so the app does not require the hidapi package to be installed.
HIDLIB=$(ldconfig -p | awk '/libhidapi-hidraw\.so\.0 /{print $NF; exit}' || true)
if [ -n "$HIDLIB" ]; then
  cp -L "$HIDLIB" dist/msi-rgb-control/_internal/
fi

mkdir -p AppDir/usr
cp -r dist/msi-rgb-control AppDir/usr/msi-rgb-control
cp msi-rgb-control.svg AppDir/msi-rgb-control.svg
cp msi-rgb-control.svg AppDir/.DirIcon
cat > AppDir/msi-rgb-control.desktop <<DESK
[Desktop Entry]
Type=Application
Name=MSI RGB Control
Comment=Control RGB lighting on the MSI laptop (v${APP_VERSION})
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
