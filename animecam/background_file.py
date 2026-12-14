"""Lossless PNG import/export and opt-in, device-specific backgrounds."""
import hashlib
from pathlib import Path
import struct
import sys
from tempfile import NamedTemporaryFile

import cv2
import numpy as np

from animecam.config import Settings

PNG_HEADER = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"
MAX_PIXELS = 16 * 1024 * 1024
MAX_FILE_BYTES = 64 * 1024 * 1024


def camera_background_path(directory: Path | None, settings: Settings) -> Path | None:
    """A name or an enumeration index can move to a different physical camera."""
    identifier = settings.camera_device_id
    if directory is None or settings.camera_mode != "shared" or not identifier:
        return None
    if sys.platform == "win32":
        identifier = identifier.casefold()
    key = hashlib.sha256(identifier.encode("utf-8")).hexdigest()
    return directory / f"{key}.png"


def read_background(path: Path, *, expected_size: tuple[int, int] | None = None) -> np.ndarray:
    with path.open("rb") as stream:
        header = stream.read(24)
        if len(header) != 24 or not header.startswith(PNG_HEADER):
            raise ValueError("Hãy chọn tệp ảnh PNG.")
        width, height = struct.unpack(">II", header[16:24])
        if not width or not height or width * height > MAX_PIXELS:
            raise ValueError("Kích thước ảnh PNG vượt giới hạn.")
        if expected_size is not None and (width, height) != expected_size:
            w, h = expected_size
            raise ValueError(f"Nền đã lưu {width} × {height} không khớp webcam {w} × {h}.")
        data = stream.read(MAX_FILE_BYTES - len(header) + 1)
    if len(header) + len(data) > MAX_FILE_BYTES:
        raise ValueError("Tệp PNG lớn hơn 64 MiB.")
    try:
        image = cv2.imdecode(np.frombuffer(header + data, np.uint8), cv2.IMREAD_COLOR)
    except cv2.error as exc:
        raise ValueError("Tệp PNG bị lỗi.") from exc
    if image is None or image.shape != (height, width, 3):
        raise ValueError("Tệp PNG bị lỗi.")
    image.flags.writeable = False
    return image


def write_background(path: Path, image: np.ndarray) -> None:
    if path.suffix.lower() != ".png":
        raise ValueError("Tên tệp cần có đuôi .png.")
    if image.ndim != 3 or image.shape[2] != 3 or image.dtype != np.uint8:
        raise ValueError("Ảnh nền cần có ba kênh màu 8 bit.")
    if not 0 < image.shape[0] * image.shape[1] <= MAX_PIXELS:
        raise ValueError("Kích thước ảnh PNG vượt giới hạn.")
    try:
        ok, encoded = cv2.imencode(".png", image)
    except cv2.error as exc:
        raise ValueError("Không tạo được ảnh PNG.") from exc
    if not ok or encoded.nbytes > MAX_FILE_BYTES:
        raise ValueError("Không tạo được ảnh PNG trong giới hạn 64 MiB.")
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".nen-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(encoded)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
