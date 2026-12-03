"""Windows 11 virtual camera registration and compositor output."""
import ctypes
from ctypes import wintypes
from pathlib import Path
import sys
from threading import Lock

import cv2
import numpy as np

from animecam.config import resource_root

WIDTH, HEIGHT = 1280, 720


def supported():
    return sys.platform == "win32" and sys.getwindowsversion().build >= 22000


def nv12_frame(bgr):
    height, width = bgr.shape[:2]
    if (width, height) != (WIDTH, HEIGHT):
        scale = min(WIDTH / width, HEIGHT / height)
        w, h = min(WIDTH, max(2, round(width * scale))), min(HEIGHT, max(2, round(height * scale)))
        image = cv2.resize(bgr, (w, h), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
        bgr = np.zeros((HEIGHT, WIDTH, 3), np.uint8)
        x, y = (WIDTH - w) // 2, (HEIGHT - h) // 2
        bgr[y:y + h, x:x + w] = image
    planar = cv2.cvtColor(bgr, cv2.COLOR_BGR2YUV_I420).reshape(-1)
    luma_size = WIDTH * HEIGHT
    chroma_size = luma_size // 4
    result = np.empty_like(planar)
    result[:luma_size] = planar[:luma_size]
    result[luma_size::2] = planar[luma_size:luma_size + chroma_size]
    result[luma_size + 1::2] = planar[luma_size + chroma_size:]
    return result


def _library():
    root = resource_root()
    path = root / "native" / "virtual_camera_output.dll"
    if not getattr(sys, "frozen", False):
        path = root / "artifacts" / "native" / path.name
    dll = ctypes.WinDLL(str(Path(path).resolve()))
    specs = {
        "tc_open": (wintypes.LONG, [ctypes.POINTER(ctypes.c_void_p)]),
        "tc_demand": (wintypes.LONG, [ctypes.c_void_p]),
        "tc_publish": (None, [ctypes.c_void_p, ctypes.c_void_p]),
        "tc_close": (None, [ctypes.c_void_p]),
    }
    for name, (result, arguments) in specs.items():
        function = getattr(dll, name)
        function.restype, function.argtypes = result, arguments
    return dll


class WindowsCameraOutput:
    def __init__(self):
        self._dll = None
        self._handle = None
        self._forwarding = False
        self._lock = Lock()

    @property
    def active(self):
        return self._handle is not None

    def start(self):
        if self.active:
            return
        if not supported():
            raise RuntimeError("Camera ảo Teleportation Cam cần Windows 11.")
        try:
            self._dll = self._dll or _library()
        except OSError as exc:
            raise RuntimeError("Thiếu thư viện camera ảo. Hãy cài lại ứng dụng.") from exc
        handle = ctypes.c_void_p()
        result = self._dll.tc_open(ctypes.byref(handle)) & 0xFFFFFFFF
        if result == 0x80070002:
            raise RuntimeError("Chạy lại bộ cài và chọn Camera ảo Teleportation Cam.")
        if result == 0x80070005:
            raise RuntimeError("Kiểm tra quyền truy cập camera trong Cài đặt Windows.")
        if result:
            raise RuntimeError(f"Không bật được Teleportation Cam (0x{result:08X}).")
        with self._lock:
            self._handle = handle

    def demand(self):
        if not self.active:
            return False
        result = self._dll.tc_demand(self._handle)
        if result < 0:
            raise RuntimeError(f"Camera ảo báo lỗi (0x{result & 0xFFFFFFFF:08X}).")
        return result == 0

    def set_forwarding(self, enabled):
        with self._lock:
            self._forwarding = enabled
            if not enabled and self._handle:
                self._dll.tc_publish(self._handle, None)

    def send(self, frame):
        if not self._handle or not self._forwarding:
            return
        encoded = nv12_frame(frame)
        with self._lock:
            if self._handle and self._forwarding:
                self._dll.tc_publish(self._handle, encoded.ctypes.data)

    def close(self):
        with self._lock:
            handle, self._handle = self._handle, None
            self._forwarding = False
        if handle:
            self._dll.tc_close(handle)
