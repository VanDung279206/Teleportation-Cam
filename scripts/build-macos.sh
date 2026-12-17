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
"$python_exe" -c 'from PIL import Image; Image.open("assets/teleportationcam.png").save("artifacts/teleportationcam.icns")'
"$python_exe" -m pytest -q
TELEPORTATIONCAM_BUILD_NAME=TeleportationCam "$python_exe" -m PyInstaller --noconfirm --clean installer/TeleportationCam.spec

app="dist/Teleportation Cam.app"
exe="$app/Contents/MacOS/TeleportationCam"
plist="$app/Contents/Info.plist"
cmp LICENSE "$app/Contents/Resources/licenses/LICENSE"
test "$(lipo -archs "$exe")" = arm64
test "$(/usr/libexec/PlistBuddy -c 'Print CFBundleDisplayName' "$plist")" = 'Teleportation Cam'
test "$(/usr/libexec/PlistBuddy -c 'Print CFBundleExecutable' "$plist")" = 'TeleportationCam'
test "$(/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' "$plist")" = "$version"
test "$(/usr/libexec/PlistBuddy -c 'Print LSMinimumSystemVersion' "$plist")" = 14.0
test -n "$(/usr/libexec/PlistBuddy -c 'Print NSCameraUsageDescription' "$plist")"
codesign --verify --deep --strict "$app"
"$exe" --runtime-smoke
"$exe" --ui-smoke --screenshot artifacts/macos-ui.png
test -s artifacts/macos-ui.png

scratch="$(mktemp -d "${TMPDIR:-/tmp}/teleportation-cam.XXXXXX")"
volume="$scratch/volume"
mounted=0
cleanup() {
    if (( mounted )); then
        hdiutil detach "$volume" || return
    fi
    rm -rf -- "$scratch"
}
trap cleanup EXIT
mkdir "$scratch/payload" "$volume"
ditto "$app" "$scratch/payload/Teleportation Cam.app"
ln -s /Applications "$scratch/payload/Applications"
name="TeleportationCam-$version-macOS-arm64.dmg"
hdiutil create -ov -volname 'Teleportation Cam' -fs HFS+ -format UDZO -srcfolder "$scratch/payload" "dist/$name"
hdiutil verify "dist/$name"
hdiutil attach -readonly -nobrowse -mountpoint "$volume" "dist/$name"
mounted=1
test "$(readlink "$volume/Applications")" = /Applications
codesign --verify --deep --strict "$volume/Teleportation Cam.app"
hdiutil detach "$volume"
mounted=0
(cd dist && shasum -a 256 "$name" > SHA256SUMS-macOS.txt)
