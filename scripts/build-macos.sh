#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 ]]; then
    echo 'This build requires an Apple Silicon Mac.' >&2
    exit 1
fi
python_exe="${PYTHON:-python3}"
"$python_exe" -c 'import platform, sys; assert platform.machine() == "arm64" and sys.version_info[:2] == (3, 12)'
version="$("$python_exe" -c 'from animecam import __version__; print(__version__)')"
mkdir -p artifacts/native dist
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-cocoa}"
export PYTHONFAULTHANDLER=1

xcrun clang++ -std=c++17 -arch arm64 -mmacosx-version-min=14.0 -dynamiclib -fobjc-arc -O2 \
    -Wno-deprecated-declarations native/macos_camera.mm \
    -framework Foundation -framework AVFoundation -framework CoreMedia -framework CoreVideo \
    -o artifacts/native/macos_camera.dylib
"$python_exe" -m animecam.models --download
"$python_exe" -c 'from PIL import Image; Image.open("assets/animecam.png").save("artifacts/animecam.icns")'
"$python_exe" -m pytest -q
ANIMECAM_BUILD_NAME=AnimeCamFX "$python_exe" -m PyInstaller --noconfirm --clean installer/AnimeCamFX.spec

app="dist/AnimeCam FX.app"
exe="$app/Contents/MacOS/AnimeCamFX"
test "$(lipo -archs "$exe")" = arm64
/usr/libexec/PlistBuddy -c 'Print NSCameraUsageDescription' "$app/Contents/Info.plist"
codesign --verify --deep --strict "$app"
"$exe" --runtime-smoke
"$exe" --ui-smoke --screenshot artifacts/macos-ui.png
test -s artifacts/macos-ui.png

staging="$(mktemp -d "${TMPDIR:-/tmp}/teleportation-cam.XXXXXX")"
trap 'rm -rf -- "$staging"' EXIT
ditto "$app" "$staging/AnimeCam FX.app"
ln -s /Applications "$staging/Applications"
name="TeleportationCam-$version-macOS-arm64.dmg"
hdiutil create -ov -volname 'Teleportation Cam' -fs HFS+ -format UDZO -srcfolder "$staging" "dist/$name"
hdiutil verify "dist/$name"
(cd dist && shasum -a 256 "$name" > SHA256SUMS-macOS.txt)
