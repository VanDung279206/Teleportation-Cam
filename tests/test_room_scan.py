from types import SimpleNamespace

import numpy as np
import pytest

from animecam.room_scan import RoomScan
from animecam.tracking import Observation


def sample(scan, room, mask, start, observation=None, count=5):
    frame = room.copy()
    frame[mask > 0] = (252, 4, 250)
    for i in range(count):
        scan.update(frame, mask, observation or Observation(None, ""), start + 0.1 * i)


def test_two_poses_recover_room_at_source_resolution_without_any_empty_frame():
    scan = RoomScan(object(), (1280, 720))
    room = np.random.default_rng(32).integers(45, 185, (720, 1280, 3), np.uint8)
    left = np.zeros(room.shape[:2], np.float32)
    left[90:, 100:540] = 1
    sample(scan, room, left, 0)
    first = scan.preview
    assert 0.5 < first.coverage < 0.8 and not first.ready
    assert not np.any(np.all(first.image == (252, 4, 250), axis=2))
    with pytest.raises(ValueError):
        scan.result(first)
    right = np.fliplr(left)
    sample(scan, room + np.array([9, 12, 6], np.uint8), right, 0.5)
    assert scan.preview.ready and not scan.preview.filled
    with pytest.raises(ValueError):
        scan.result(first)
    result = scan.result(scan.preview)
    assert not result.flags.writeable
    np.testing.assert_array_equal(result, room)


def test_missing_area_requires_manual_fill_and_never_changes_observed_pixels():
    scan = RoomScan(object(), (320, 180))
    room = np.full((180, 320, 3), 120, np.uint8)
    mask = np.zeros(room.shape[:2], np.float32)
    mask[80:100, 130:160] = 1
    sample(scan, room, mask, 0)
    assert scan.preview.can_fill and not scan.preview.ready
    scan.fill()
    assert scan.preview.filled and scan.preview.ready and scan.preview.coverage < 1
    result = scan.result(scan.preview)
    np.testing.assert_array_equal(result[:, :120], room[:, :120])
    assert np.max(np.abs(result.astype(int) - 120)) < 10


def test_large_gap_and_camera_motion_cannot_be_approved():
    scan = RoomScan(object(), (320, 180))
    room = np.random.default_rng(42).integers(35, 205, (180, 320, 3), np.uint8)
    left = np.zeros(room.shape[:2], np.float32)
    left[:, :120] = 1
    sample(scan, room, left, 0)
    first = scan.preview.coverage
    scan.fill()
    assert not scan.preview.ready
    sample(scan, np.roll(room, 15, axis=1), np.fliplr(left), 0.5)
    assert "thay đổi" in scan.preview.hint and scan.preview.coverage == first
    sample(scan, room, np.fliplr(left), 1.0)
    np.testing.assert_array_equal(scan.result(scan.preview), room)


def test_tracking_vetoes_failed_masks_and_excludes_hands_and_face():
    room = np.full((180, 320, 3), 120, np.uint8)
    mask = np.zeros(room.shape[:2], np.float32)
    scan = RoomScan(object(), (320, 180))
    point = SimpleNamespace(x=0.7, y=0.5)
    observation = Observation(None, "", hands=[[point]], face=[SimpleNamespace(x=0.4, y=0.5)])
    sample(scan, room, mask, 0, observation)
    assert scan.preview.coverage == 0
    mask[:, :50] = 1
    sample(scan, room, mask, 0.5, observation)
    for x in (128, 224):
        assert scan.preview.image[90, x, 0] != 120
    assert scan.preview.image[90, 300, 0] == 120


def test_stalled_samples_dark_frames_and_nan_masks_break_streak():
    room = np.full((120, 160, 3), 120, np.uint8)
    mask = np.zeros(room.shape[:2], np.float32)
    scan = RoomScan(object(), (160, 120))
    sample(scan, room, mask, 0, count=3)
    sample(scan, room, mask, 1, count=3)
    sample(scan, room, mask + np.nan, 1.3, count=2)
    sample(scan, room, mask, 1.5, count=3)
    sample(scan, room * 0, mask, 1.8, count=2)
    sample(scan, room, mask, 2, count=3)
    assert scan.preview.coverage == 0


def test_selection_replaces_only_the_requested_region_and_invalidates_the_old_preview():
    scan = RoomScan(object(), (320, 180))
    room = np.full((180, 320, 3), 115, np.uint8)
    mask = np.zeros(room.shape[:2], np.float32)
    sample(scan, room, mask, 0)
    old = scan.preview
    scan.rescan((0.25, 0, 0.5, 0.5))
    assert not scan.preview.ready and scan.preview.coverage == 0.875
    changed = room.copy()
    changed[:90, 80:160] = 182
    sample(scan, changed, mask, 0.5)
    with pytest.raises(ValueError):
        scan.result(old)
    np.testing.assert_array_equal(scan.result(scan.preview), changed)
