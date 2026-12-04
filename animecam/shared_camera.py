"""Small ctypes adapter for Windows Frame Server read-only capture."""
import ctypes
from dataclasses import dataclass
from pathlib import Path
import sys

import cv2
import numpy as np

from animecam.config import resource_root


def library_path():
    if getattr(sys, "frozen", False):
        return resource_root() / "native" / "shared_camera.dll"
    return Path(__file__).resolve().parents[1] / "artifacts" / "native" / "shared_camera.dll"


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
    if sys.platform != "win32":
        return []
    devices = []
    visitor = ctypes.CFUNCTYPE(None, ctypes.c_wchar_p, ctypes.c_wchar_p)
    callback = visitor(lambda identifier, name: devices.append(CameraDevice(identifier, name or "Webcam")))
    dll = _load_library()
    dll.ac_list.argtypes = [visitor]
    dll.ac_list.restype = ctypes.c_int32
    SharedCamera._check(dll.ac_list(callback))
    return devices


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
            raise RuntimeError(
                f"Không đọc được camera dùng chung (0x{result & 0xffffffff:08X}). "
                "Hãy thử camera khác hoặc chế độ Tương thích."
            )

    def open(self):
        self.dll = _load_library()
        if isinstance(self.index, str):
            open_device = self.dll.ac_open_device
            argument = ctypes.c_wchar_p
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
        self._check(open_device(self.index, ctypes.byref(self.handle)))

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
