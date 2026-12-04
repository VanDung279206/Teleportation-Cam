import cv2
import numpy as np

from animecam.lighting import BackgroundLighting


def room():
    return np.random.default_rng(53).integers(48, 190, (96, 160, 3), dtype=np.uint8)


def test_hidden_lighting_adjusts_only_saved_pixels_and_ramps_both_ways():
    saved = room()
    original = saved.copy()
    live = saved + 15
    live[18:85, 56:104] = (5, 35, 250)
    mask = np.zeros(saved.shape[:2], np.float32)
    mask[18:85, 56:104] = 1
    light = BackgroundLighting()
    offsets = []
    for tick in range(20):
        light.update(saved, live, mask, tick * 0.25)
        output = light.image(saved)
        offset = int(output[0, 0, 0]) - int(saved[0, 0, 0])
        np.testing.assert_array_equal(output, saved + offset)
        offsets.append(offset)
    assert offsets[:2] == [0, 0] and offsets[-1] == 15
    assert np.all((0 <= np.diff(offsets)) & (np.diff(offsets) <= 2))
    for tick in range(20, 45):
        light.update(saved, saved, mask, tick * 0.25)
    assert light.image(saved) is saved
    np.testing.assert_array_equal(saved, original)


def test_lighting_rejects_local_changes_motion_saturation_and_occlusion():
    saved = room()
    mask = np.zeros(saved.shape[:2], np.float32)
    local = saved.copy()
    local[:48, :80] += 17
    moved = np.roll(saved, 19, axis=1)
    cases = ((local, mask), (moved, mask), (saved + 30, mask),
             (saved + 16, np.ones_like(mask)), (saved + 16, np.full_like(mask, np.nan)))
    for frame, obstruction in cases:
        light = BackgroundLighting()
        for tick in range(20):
            light.update(saved, frame, obstruction, tick * 0.25)
        assert light.image(saved) is saved


def test_lighting_drops_stale_evidence_and_resets_for_recaptured_image():
    saved = room()
    mask = np.zeros(saved.shape[:2], np.float32)
    light = BackgroundLighting()
    live = cv2.subtract(saved, (12, 12, 12, 0))
    for now in (0, 0.25, 4, 8):
        light.update(saved, live, mask, now)
    assert light.image(saved) is saved
    for tick in range(33, 55):
        light.update(saved, live, mask, tick * 0.25)
    np.testing.assert_array_equal(light.image(saved), live)
    last = light.image(saved)
    light.pause()
    assert light.image(saved) is last
    replacement = saved + 20
    light.update(replacement, replacement, mask, 14)
    assert light.image(replacement) is replacement
