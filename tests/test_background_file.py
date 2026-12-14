import struct

import numpy as np
import pytest

from animecam.background_file import PNG_HEADER, camera_background_path, read_background, write_background
from animecam.config import Settings


def test_remembered_background_uses_stable_device_identity_only(tmp_path):
    from dataclasses import replace

    camera = Settings(camera_device_id="../usb\\phòng A", camera_device_name="Camera USB")
    first = camera_background_path(tmp_path, camera)
    assert first.parent == tmp_path and first.suffix == ".png" and len(first.stem) == 64
    assert camera_background_path(tmp_path, replace(camera, camera_index=4, camera_device_name="New")) == first
    assert camera_background_path(tmp_path, replace(camera, camera_device_id="other")) != first
    assert camera_background_path(tmp_path, replace(camera, camera_mode="compatibility")) is None
    assert camera_background_path(tmp_path, Settings()) is None
    assert camera_background_path(None, camera) is None
    assert not list(tmp_path.iterdir())


def test_png_round_trip_preserves_original_pixels_and_overwrites_atomically(tmp_path):
    name = tmp_path / "nền trống.png"
    image = np.random.default_rng(4).integers(0, 256, (120, 160, 3), dtype=np.uint8)
    write_background(name, image)
    loaded = read_background(name)
    np.testing.assert_array_equal(loaded, image)
    assert not loaded.flags.writeable
    write_background(name, 255 - image)
    np.testing.assert_array_equal(read_background(name), 255 - image)
    assert list(tmp_path.iterdir()) == [name]


def test_png_reader_rejects_non_png_and_invalid_dimensions(tmp_path):
    name = tmp_path / "invalid.png"
    name.write_bytes(b"JPEG" * 24)
    with pytest.raises(ValueError, match="chọn tệp ảnh PNG"):
        read_background(name)
    name.write_bytes(PNG_HEADER + struct.pack(">II", 99999, 5000))
    with pytest.raises(ValueError, match="vượt giới hạn"):
        read_background(name)
    name.write_bytes(PNG_HEADER + struct.pack(">II", 160, 120))
    with pytest.raises(ValueError, match="Tệp PNG bị lỗi"):
        read_background(name)
