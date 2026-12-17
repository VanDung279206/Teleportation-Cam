# -*- mode: python ; coding: utf-8 -*-
"""Lean desktop release: no developer entry point, guides, or video-file decoder."""
import os
import re
import sys
from pathlib import Path
from importlib.metadata import PackageNotFoundError, distribution

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs
from animecam import APP_NAME, APP_ID, __version__

root = Path(SPECPATH).parent
mac = sys.platform == "darwin"
name = os.environ.get("TELEPORTATIONCAM_BUILD_NAME", APP_ID)
if not re.fullmatch(r"[A-Za-z][A-Za-z0-9._-]{0,60}", name):
    raise ValueError("Invalid build name")

datas = [(str(root / "models"), "models")]
for asset in ("teleportationcam.ico", "goku-instant-transmission.mp3", "sound-source.json", "check.svg", "up.svg", "down.svg"):
    datas.append((str(root / "assets" / asset), "assets"))
for notice in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
    datas.append((str(root / notice), "licenses"))
# Keep dependency license texts, rather than shipping development documentation.
for package in ("mediapipe", "opencv-contrib-python", "numpy", "PySide6-Essentials", "shiboken6",
                "pyvirtualcam", "sounddevice", "soundfile", "matplotlib", "pillow", "contourpy",
                "kiwisolver", "fonttools", "packaging", "pyparsing", "python-dateutil", "six",
                "cffi", "pycparser", "cycler"):
    try:
        dist = distribution(package)
    except PackageNotFoundError:
        # Transitive packages vary by platform and by their installed versions.
        continue
    for file in dist.files or ():
        if any(part.lower().startswith(("license", "copying", "notice")) for part in file.parts):
            source = Path(dist.locate_file(file))
            if source.is_file():
                datas.append((str(source), f"licenses/{package}/{file.parent.as_posix()}"))
datas += collect_data_files("mediapipe", excludes=["**/test*", "**/__pycache__/*"])
native = root / "artifacts" / "native"
native_files = ("macos_camera.dylib",) if mac else ("shared_camera.dll", "virtual_camera_output.dll")
obs_backend = "pyvirtualcam._native_macos_obs_cmioextension" if mac else "pyvirtualcam._native_windows_obs"

a = Analysis(
    [str(root / "launcher.py")], pathex=[str(root)],
    binaries=[*collect_dynamic_libs("mediapipe"),
              *((str(native / filename), "native") for filename in native_files)], datas=datas,
    hiddenimports=[obs_backend],
    hookspath=[], hooksconfig={"matplotlib": {"backends": ["Agg"]}}, runtime_hooks=[],
    excludes=["tensorflow", "torch", "IPython", "pytest", "tools", "tests", "tkinter"],
    noarchive=False, optimize=1,
)
# DirectShow / Media Foundation webcam capture does not use the separate FFmpeg
# plugin. The app has no video-file playback or recording feature.
a.binaries = [entry for entry in a.binaries if not Path(entry[0]).name.lower().startswith("opencv_videoio_ffmpeg")]
pyz = PYZ(a.pure)
version_resource = None
if sys.platform == "win32":
    from PyInstaller.utils.win32 import versioninfo as vi

    version_tuple = (*map(int, __version__.split(".")), 0)
    version_resource = vi.VSVersionInfo(
        ffi=vi.FixedFileInfo(filevers=version_tuple, prodvers=version_tuple, fileType=1),
        kids=[
            vi.StringFileInfo([vi.StringTable("040904B0", [
                vi.StringStruct("ProductName", APP_NAME),
                vi.StringStruct("FileDescription", APP_NAME),
                vi.StringStruct("InternalName", APP_ID),
                vi.StringStruct("OriginalFilename", APP_ID + ".exe"),
                vi.StringStruct("FileVersion", __version__),
                vi.StringStruct("ProductVersion", __version__),
            ])]),
            vi.VarFileInfo([vi.VarStruct("Translation", [1033, 1200])]),
        ],
    )
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name=name,
    debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
    console=False, disable_windowed_traceback=False,
    icon=None if mac else str(root / "assets" / "teleportationcam.ico"),
    target_arch="arm64" if mac else None,
    version=version_resource,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name=name)
if mac:
    app = BUNDLE(
        coll, name=f"{APP_NAME}.app", icon=str(root / "artifacts" / "teleportationcam.icns"),
        # Preserve the identity associated with existing macOS camera permissions.
        bundle_identifier="com.teleportationcam.animecamfx", version=__version__,
        info_plist={
            "CFBundleName": APP_NAME,
            "CFBundleDisplayName": APP_NAME,
            "LSMinimumSystemVersion": "14.0",
            "NSCameraUsageDescription": "Teleportation Cam cần webcam để tạo hiệu ứng dịch chuyển.",
            "NSCameraUseContinuityCameraDeviceType": True,
            "NSHighResolutionCapable": True,
        },
    )
