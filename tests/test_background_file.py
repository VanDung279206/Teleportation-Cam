import struct

import numpy as np
import pytest

from animecam.background_file import PNG_HEADER, read_background, write_background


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
