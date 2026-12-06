# -*- mode: python ; coding: utf-8 -*-
"""Lean desktop release: no developer entry point, guides, or video-file decoder."""
import os
import re
import sys
from pathlib import Path
from importlib.metadata import PackageNotFoundError, distribution

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

root = Path(SPECPATH).parent
mac = sys.platform == "darwin"
name = os.environ.get("ANIMECAM_BUILD_NAME", "AnimeCamFX")
if not re.fullmatch(r"[A-Za-z][A-Za-z0-9._-]{0,60}", name):
    raise ValueError("Invalid build name")

datas = [(str(root / "models"), "models")]
for asset in ("animecam.ico", "goku-instant-transmission.mp3", "sound-source.json", "check.svg", "up.svg", "down.svg"):
    datas.append((str(root / "assets" / asset), "assets"))
datas.append((str(root / "THIRD_PARTY_NOTICES.md"), "licenses"))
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
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name=name,
    debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
    console=False, disable_windowed_traceback=False,
    icon=None if mac else str(root / "assets" / "animecam.ico"),
    target_arch="arm64" if mac else None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name=name)
if mac:
    from animecam import __version__

    app = BUNDLE(
        coll, name="AnimeCam FX.app", icon=str(root / "artifacts" / "animecam.icns"),
        bundle_identifier="com.teleportationcam.animecamfx", version=__version__,
        info_plist={
            "CFBundleDisplayName": "AnimeCam FX",
            "LSMinimumSystemVersion": "14.0",
            "NSCameraUsageDescription": "AnimeCam FX cần webcam để tạo hiệu ứng dịch chuyển.",
            "NSCameraUseContinuityCameraDeviceType": True,
            "NSHighResolutionCapable": True,
        },
    )
