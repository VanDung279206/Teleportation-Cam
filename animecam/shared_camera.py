"""ctypes adapter for Windows Frame Server and macOS AVFoundation."""
import ctypes
from dataclasses import dataclass
from pathlib import Path
import sys

import cv2
import numpy as np

from animecam import APP_NAME
from animecam.config import resource_root


def library_path():
    name = "macos_camera.dylib" if sys.platform == "darwin" else "shared_camera.dll"
    if getattr(sys, "frozen", False):
        return resource_root() / "native" / name
    return Path(__file__).resolve().parents[1] / "artifacts" / "native" / name


class CameraMissing(RuntimeError):
    pass


@dataclass(frozen=True)
class CameraDevice:
    identifier: str
    name: str


def _load_library():
    path = library_path()
    if not path.is_file():
        raise RuntimeError("Thiếu thành phần camera dùng chung. Hãy cài lại ứng dụng.")
    return ctypes.CDLL(str(path))


def list_cameras():
    if sys.platform not in ("win32", "darwin"):
        return []
    devices = []
    string = ctypes.c_char_p if sys.platform == "darwin" else ctypes.c_wchar_p
    visitor = ctypes.CFUNCTYPE(None, string, string)

    def add_camera(identifier, name):
        if isinstance(identifier, bytes):
            identifier = identifier.decode("utf-8", errors="replace")
            name = name.decode("utf-8", errors="replace") if name else ""
        if identifier:
            devices.append(CameraDevice(identifier, name or "Webcam"))

    callback = visitor(add_camera)
    dll = _load_library()
    dll.ac_list.argtypes = [visitor]
    dll.ac_list.restype = ctypes.c_int32
    SharedCamera._check(dll.ac_list(callback))
    return devices


def mac_camera_permission():
    dll = _load_library()
    dll.ac_camera_permission.argtypes = []
    dll.ac_camera_permission.restype = ctypes.c_int
    return dll.ac_camera_permission()


def request_mac_camera_permission():
    dll = _load_library()
    dll.ac_request_camera_permission.argtypes = []
    dll.ac_request_camera_permission.restype = None
    dll.ac_request_camera_permission()


class SharedCamera:
    """Open, poll and close on the same worker thread (COM apartment owner)."""

    def __init__(self, index):
        self.index = index
        self.handle = ctypes.c_void_p()
        self.buffer = None
        self.sequence = 0
        self.dll = None

    @staticmethod
    def _check(result):
        if (result & 0xFFFFFFFF) == 0xC00D36D5:
            raise CameraMissing("Không tìm thấy webcam đã chọn.")
        if result < 0:
            if sys.platform == "darwin":
                if (result & 0xFFFFFFFF) == 0x80070005:
                    raise RuntimeError(f"Cho phép {APP_NAME} dùng camera trong Cài đặt hệ thống → Quyền riêng tư & Bảo mật.")
                raise RuntimeError(f"Không mở được webcam qua AVFoundation (0x{result & 0xFFFFFFFF:08X}).")
            raise RuntimeError(
                f"Không đọc được camera dùng chung (0x{result & 0xffffffff:08X}). "
                "Hãy thử camera khác hoặc chế độ Tương thích."
            )

    def open(self):
        self.dll = _load_library()
        if isinstance(self.index, str):
            open_device = self.dll.ac_open_device
            argument = ctypes.c_char_p if sys.platform == "darwin" else ctypes.c_wchar_p
        else:
            open_device = self.dll.ac_open
            argument = ctypes.c_int
        open_device.argtypes = [argument, ctypes.POINTER(ctypes.c_void_p)]
        open_device.restype = ctypes.c_int32
        self.dll.ac_frame.argtypes = [
            ctypes.c_void_p, ctypes.c_uint64, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint,
            ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint64),
        ]
        self.dll.ac_frame.restype = ctypes.c_int32
        self.dll.ac_close.argtypes = [ctypes.c_void_p]
        self.dll.ac_close.restype = None
        selector = self.index.encode("utf-8") if argument is ctypes.c_char_p else self.index
        self._check(open_device(selector, ctypes.byref(self.handle)))

    def read(self, timeout=200):
        width, height, sequence = ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint64()
        for _ in range(3):
            result = self.dll.ac_frame(
                self.handle, self.sequence, timeout,
                None if self.buffer is None else self.buffer.ctypes.data,
                0 if self.buffer is None else self.buffer.nbytes,
                ctypes.byref(width), ctypes.byref(height), ctypes.byref(sequence),
            )
            self._check(result)
            if result == 1:
                return None
            if result == 2:
                if not 0 < width.value * height.value <= 32 * 1024 * 1024:
                    raise RuntimeError("Kích thước hình camera không hợp lệ.")
                self.buffer = np.empty((height.value, width.value, 4), dtype=np.uint8)
                continue
            self.sequence = sequence.value
            count = height.value * width.value * 4
            bgra = self.buffer.reshape(-1)[:count].reshape(height.value, width.value, 4)
            return cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR)
        raise RuntimeError("Camera liên tục đổi kích thước hình. Hãy bật lại camera.")

    def close(self):
        if self.handle.value:
            self.dll.ac_close(self.handle)
            self.handle = ctypes.c_void_p()
