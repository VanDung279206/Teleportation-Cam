from types import SimpleNamespace

import numpy as np
import pytest

import animecam.motion as motion
from animecam.lighting import BackgroundLighting
from animecam.tracking import Observation


def sample(recorder, tick, *, hand=False, face=False, occupied=False):
    frame = np.full((120, 160, 3), 100, np.uint8)
    frame[30:70, 20:60] = 40 + tick % 150
    mask = np.full(frame.shape[:2], float(occupied), np.float32)
    observation = Observation(None, "", hands=[object()] if hand else [], face=object() if face else None)
    recorder.update(frame, mask, observation, tick / 30)


def record():
    recorder = motion.RoomRecorder(object(), (160, 120))
    for i in range(180):
        sample(recorder, i)
    return recorder.progress.clip


def test_recording_is_bounded_and_playback_is_clock_driven_with_a_soft_seam():
    clip = record()
    assert 55 <= len(clip.frames) <= 60
    assert sum(data.nbytes for data in clip.frames) <= motion.MAX_BYTES
    assert not any(data.flags.writeable for data in clip.frames)
    player = motion.LoopPlayer(clip)
    assert not np.array_equal(player.render(0), player.render(2))
    np.testing.assert_array_equal(player.render(0), player.render(4.5))
    before, after = player.render(4.49999), player.render(4.5)
    assert np.abs(before.astype(float) - after).mean() < 1
    first, second, weight = clip.at(4.25)
    assert second is not None and first > second and weight == 0.5
    assert len(player.cache) <= 2


@pytest.mark.parametrize("signal", ["hand", "face", "occupied"])
def test_person_between_samples_discards_every_previous_frame(signal):
    recorder = motion.RoomRecorder(object(), (160, 120))
    for i in range(130):
        sample(recorder, i)
    assert recorder.progress.percent > 65
    sample(recorder, 130, **{signal: True})
    assert not recorder._samples and recorder.progress.percent == 0
    for i in range(131, 250):
        sample(recorder, i)
    assert recorder.progress.clip is None
    for i in range(250, 310):
        sample(recorder, i)
    assert recorder.progress.clip is not None


def test_disconnect_large_scene_change_and_invalid_mask_discard_unfinished_clip():
    for case in ("gap", "scene", "invalid"):
        recorder = motion.RoomRecorder(object(), (160, 120))
        for i in range(90):
            sample(recorder, i)
        image = np.full((120, 160, 3), 200 if case == "scene" else 100, np.uint8)
        mask = np.full((120, 160), np.nan if case == "invalid" else 0, np.float32)
        recorder.update(image, mask, Observation(None, ""), 4 if case == "gap" else 3)
        assert not recorder._samples and recorder.progress.percent == 0


def test_memory_limit_releases_draft_and_high_resolution_replays_at_input_size(monkeypatch):
    recorder = motion.RoomRecorder(object(), (1920, 1080))
    assert recorder.encode_size == (1280, 720)
    monkeypatch.setattr(motion, "MAX_BYTES", 15)
    for i in range(35):
        sample(recorder, i)
    assert recorder.progress.failed and not recorder._samples
    image = np.full((720, 1280, 3), 145, np.uint8)
    clip = SimpleNamespace(size=(1920, 1080), at=lambda t: (0, None, 0), decode=lambda i: image)
    player = motion.LoopPlayer(clip)
    assert player.render(1).shape == (1080, 1920, 3)
    assert player.render(1, full_size=False) is image


def test_motion_adjustment_preserves_original_and_saturates_bright_pixels():
    lighting = BackgroundLighting()
    image = np.full((12, 14, 3), (5, 100, 250), np.uint8)
    lighting._offset = 12
    np.testing.assert_array_equal(lighting.adjust_motion(image)[0, 0], [17, 112, 255])
    lighting._offset = -12
    np.testing.assert_array_equal(lighting.adjust_motion(image)[0, 0], [0, 88, 238])
    np.testing.assert_array_equal(image[0, 0], [5, 100, 250])
