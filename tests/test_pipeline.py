"""Pipeline orchestration tests with explicit test doubles, no device claims."""
import time

import numpy as np
import pytest

from animecam.background_file import camera_background_path, write_background
from animecam.config import Settings
import animecam.pipeline as module
from animecam.tracking import Observation


def install_resources(monkeypatch, fail=False, stop_after=1):
    closed, delivered = [], []
    holder = {}

    class Camera:
        connection = (False, 0)

        def __init__(self, settings):
            pass

        def open(self):
            pass

        def next_frame(self, after):
            if fail:
                raise RuntimeError("Test camera disconnected")
            return 1, time.monotonic(), np.full((120, 160, 3), (10, 30, 60), np.uint8)

        def next_frame_state(self, after):
            return self.next_frame(after), self.connection

        def close(self):
            closed.append("camera")

    class Tracker:
        def __init__(self, paths):
            pass

        def process(self, *args):
            return Observation(None, "Test blank scene")

        def close(self):
            closed.append("tracker")

    class Segmenter:
        def __init__(self, path):
            pass

        def process(self, rgb, timestamp, size):
            holder["segmentation_calls"] = holder.get("segmentation_calls", 0) + 1
            return np.zeros((size[1], size[0]), np.float32)

        def close(self):
            closed.append("segmenter")

    class Virtual:
        active = False
        frames_sent = 0

        def start(self, *args):
            self.active = True
            return "Test transport"

        def send(self, frame):
            delivered.append(frame.copy())
            self.frames_sent += 1
            if self.frames_sent >= stop_after:
                holder["worker"].stop()

        def stop(self):
            self.active = False
            closed.append("virtual")

    monkeypatch.setattr(module, "model_paths", lambda: {"selfie_segmenter.tflite": "test"})
    for name, cls in (("Camera", Camera), ("Tracker", Tracker), ("Segmenter", Segmenter), ("VirtualCamera", Virtual)):
        monkeypatch.setattr(module, name, cls)
    return closed, delivered, holder


def test_pipeline_sends_processed_frame_publishes_packet_and_releases_every_resource(monkeypatch):
    closed, delivered, holder = install_resources(monkeypatch)
    worker = module.Pipeline(Settings(width=160, height=120, enabled=False, mirror=True))
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.run()
    assert len(delivered) == 1
    np.testing.assert_array_equal(delivered[0][0, 0], [10, 30, 60])
    packet = worker.take_packet()
    assert packet.frames_sent == 1 and packet.virtual
    assert packet.inference_ms >= 0 and packet.latency_ms >= 0
    np.testing.assert_array_equal(packet.output, delivered[0])
    assert worker.take_packet() is None
    assert set(closed) == {"virtual", "camera", "tracker", "segmenter"}


def test_pipeline_handles_disconnect_and_closes_resources(monkeypatch):
    closed, _, holder = install_resources(monkeypatch, fail=True)
    worker = module.Pipeline(Settings())
    holder["worker"] = worker
    errors = []
    worker.error.connect(errors.append)
    worker.run()
    assert errors and "disconnected" in errors[0]
    assert set(closed) == {"virtual", "camera", "tracker", "segmenter"}


def test_hide_now_sends_only_background_and_never_adds_raw_debug_inset(monkeypatch):
    closed, delivered, holder = install_resources(monkeypatch)
    bg = np.full((120, 160, 3), (80, 90, 100), np.uint8)
    original_background = module.Background

    class CapturedBackground(original_background):
        def __init__(self):
            super().__init__()
            self.image = bg.copy()

    monkeypatch.setattr(module, "Background", CapturedBackground)
    worker = module.Pipeline(Settings(width=160, height=120, enabled=False, complete_hide=False, debug=True))
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.command("hide")
    worker.run()
    packet = worker.take_packet()
    assert packet.state == "HIDDEN" and packet.virtual
    np.testing.assert_array_equal(packet.saved_background, bg)
    np.testing.assert_array_equal(delivered[0], bg)
    np.testing.assert_array_equal(packet.output, bg)
    np.testing.assert_array_equal(packet.frame, bg)
    assert set(closed) == {"virtual", "camera", "tracker", "segmenter"}


def test_return_sound_is_emitted_once_only_on_accepted_return():
    from animecam.effects import InstantTransmission

    worker = module.Pipeline(Settings())
    emitted = []
    worker.return_sound.connect(lambda: emitted.append("return"))
    effect = InstantTransmission()
    settings = Settings()
    assert not worker._trigger_effect(effect, 0, False, settings)
    assert worker._trigger_effect(effect, 1, True, settings)  # quick disappearance
    assert not emitted and effect.state.value == "HIDDEN"
    assert worker._trigger_effect(effect, 2, True, settings)  # animated return
    assert emitted == ["return"] and effect.state.value == "APPEARING"
    assert not worker._trigger_effect(effect, 2.1, True, settings)
    assert emitted == ["return"]
    effect.advance(3, 0.5, settings.appear_seconds)
    assert worker._trigger_effect(effect, 4, True, settings)
    assert worker._trigger_effect(effect, 5, True, Settings(sound_enabled=False))
    assert emitted == ["return"]


def test_auto_background_wait_forces_fresh_segmentation_even_in_economy_mode(monkeypatch):
    _, delivered, holder = install_resources(monkeypatch, stop_after=3)
    worker = module.Pipeline(Settings(width=160, height=120, segmentation_every=3, auto_background=True))
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.run()
    assert len(delivered) == 3
    assert holder["segmentation_calls"] == 3


def test_shared_format_change_keeps_output_size_and_never_reveals_hidden_person(monkeypatch):
    _, delivered, holder = install_resources(monkeypatch, stop_after=2)
    saved = np.full((120, 160, 3), (70, 80, 90), np.uint8)
    original_background = module.Background

    class SavedBackground(original_background):
        def __init__(self):
            super().__init__()
            self.image = saved.copy()
            self._auto_armed = False

    def changing_frame(self, after):
        size = (120, 160, 3) if after == 0 else (240, 320, 3)
        return after + 1, time.monotonic(), np.full(size, 220, np.uint8)

    monkeypatch.setattr(module.Camera, "next_frame", changing_frame)
    monkeypatch.setattr(module, "Background", SavedBackground)
    worker = module.Pipeline(Settings(width=160, height=120, camera_mode="shared", debug=True))
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.command("hide")
    errors = []
    worker.error.connect(errors.append)
    worker.run()
    assert not errors and len(delivered) == 2
    for frame in delivered:
        np.testing.assert_array_equal(frame, saved)
    packet = worker.take_packet()
    assert packet.state == "HIDDEN" and "đổi định dạng" in packet.warning


def test_shared_format_change_invalidates_visible_background_before_next_hide(monkeypatch):
    _, delivered, holder = install_resources(monkeypatch, stop_after=2)

    def changing_frame(self, after):
        size = (120, 160, 3) if after == 0 else (180, 320, 3)
        return after + 1, time.monotonic(), np.full(size, 100, np.uint8)

    monkeypatch.setattr(module.Camera, "next_frame", changing_frame)
    worker = module.Pipeline(Settings(width=160, height=120, camera_mode="shared"))
    holder["worker"] = worker
    worker.command("virtual_start")
    errors = []
    worker.error.connect(errors.append)
    worker.run()
    assert not errors and len(delivered) == 2
    assert all(frame.shape == (120, 160, 3) for frame in delivered)
    assert not worker.take_packet().background_ready


def test_reconnect_keeps_hidden_view_frozen_on_both_outputs(monkeypatch):
    _, delivered, holder = install_resources(monkeypatch, stop_after=3)
    saved = np.full((120, 160, 3), (70, 80, 90), np.uint8)
    calls = iter((1, None, 2))
    original_background = module.Background

    class SavedBackground(original_background):
        def __init__(self):
            super().__init__()
            self.image = saved.copy()

    def reconnecting_frame(camera, after):
        value = next(calls)
        camera.connection = (True, 1) if value is None else (False, value)
        if value is not None:
            return value, time.monotonic(), np.full_like(saved, 240)

    monkeypatch.setattr(module.Camera, "next_frame", reconnecting_frame)
    monkeypatch.setattr(module, "Background", SavedBackground)
    windows_delivered = []
    worker = module.Pipeline(Settings(width=160, height=120, debug=True), frame_sink=windows_delivered.append)
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.command("hide")
    errors = []
    worker.error.connect(errors.append)
    worker.run()
    assert not errors and len(delivered) == len(windows_delivered) == 3
    for frame in delivered + windows_delivered:
        np.testing.assert_array_equal(frame, saved)
    assert worker.take_packet().state == "HIDDEN"


def test_hidden_light_adaptation_reaches_both_outputs_using_only_saved_pixels(monkeypatch):
    _, delivered, holder = install_resources(monkeypatch, stop_after=30)
    saved = np.random.default_rng(21).integers(50, 180, (120, 160, 3), dtype=np.uint8)
    live = saved + 14
    live[20:100, 58:102] = (20, 240, 20)
    original_background = module.Background

    class SavedBackground(original_background):
        def __init__(self):
            super().__init__()
            self.image = saved
            self._auto_armed = False

    def processed_mask(self, *args):
        mask = np.zeros(saved.shape[:2], np.float32)
        mask[20:100, 58:102] = 1
        return mask

    monkeypatch.setattr(module.Camera, "next_frame", lambda self, after: (after + 1, time.monotonic(), live))
    monkeypatch.setattr(module.Segmenter, "process", processed_mask)
    monkeypatch.setattr(module, "Background", SavedBackground)
    windows_delivered = []
    worker = module.Pipeline(Settings(width=160, height=120, mirror=False, debug=True),
                             frame_sink=windows_delivered.append)
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.command("hide")
    worker.run()
    assert len(delivered) == len(windows_delivered) == 30
    assert int(delivered[-1][0, 0, 0]) > int(saved[0, 0, 0])
    for obs, windows in zip(delivered, windows_delivered):
        offset = int(obs[0, 0, 0]) - int(saved[0, 0, 0])
        np.testing.assert_array_equal(obs, saved + offset)
        np.testing.assert_array_equal(obs, windows)
    packet = worker.take_packet()
    assert packet.saved_background is saved
    np.testing.assert_array_equal(packet.frame, delivered[-1])


def test_png_background_is_used_for_hide_and_wrong_geometry_keeps_it(monkeypatch):
    _, delivered, holder = install_resources(monkeypatch, stop_after=2)
    saved = np.full((120, 160, 3), (26, 83, 197), np.uint8)
    wrong_size = np.full((60, 80, 3), 255, np.uint8)
    worker = module.Pipeline(Settings(width=160, height=120, mirror=False))
    holder["worker"] = worker
    status = []
    worker.background_file_status.connect(status.append)
    worker.command("virtual_start")
    worker.command("use_background", saved)
    worker.command("hide")
    worker.command("use_background", wrong_size)
    worker.run()
    assert status[0] == "Đã dùng ảnh nền PNG."
    assert "160 × 120" in status[1]
    assert len(delivered) == 2
    for output in delivered:
        np.testing.assert_array_equal(output, saved)
    assert worker.take_packet().saved_background is saved


def test_start_hidden_blocks_the_first_frame_and_failed_toggle_until_manual_restore(monkeypatch):
    _, delivered, holder = install_resources(monkeypatch, stop_after=3)
    native = []

    def send(frame):
        native.append(frame.copy())
        if len(native) == 1:
            worker.command("trigger")  # no background to animate from
        elif len(native) == 2:
            worker.command("restore")

    worker = module.Pipeline(Settings(start_hidden=True, auto_background=False, mirror=False, debug=True),
                             frame_sink=send)
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.run()
    assert len(delivered) == len(native) == 3
    for stream in (delivered, native):
        np.testing.assert_array_equal(stream[0], module._privacy_frame(160, 120))
        np.testing.assert_array_equal(stream[1], stream[0])
        np.testing.assert_array_equal(stream[2][0, 0], [10, 30, 60])
    packet = worker.take_packet()
    assert packet.state == "VISIBLE" and not packet.privacy_locked and not packet.background_ready


def test_hide_wins_over_full_queue_and_debug_even_without_a_background(monkeypatch):
    _, delivered, holder = install_resources(monkeypatch)
    worker = module.Pipeline(Settings(enabled=False, debug=True, mirror=False))
    holder["worker"] = worker
    worker.command("virtual_start")
    for _ in range(16):
        assert worker.command("restore")
    assert not worker.command("trigger")
    assert worker.command("hide")
    worker.run()
    packet = worker.take_packet()
    assert packet.privacy_locked and packet.saved_background is None
    np.testing.assert_array_equal(packet.frame, module._privacy_frame(160, 120))
    np.testing.assert_array_equal(delivered[0], packet.frame)


@pytest.mark.parametrize("with_background", [False, True])
def test_away_lock_protects_both_outputs_until_explicit_return(monkeypatch, with_background):
    _, delivered, holder = install_resources(monkeypatch, stop_after=10)
    native, locks, countdown = [], [], []
    room = np.full((120, 160, 3), 74, np.uint8)
    locked = room if with_background else module._privacy_frame(160, 120)

    def next_frame(camera, after):
        if after:
            packet = worker.take_packet()
            countdown.append(packet.away_remaining)
            locks.append(packet.away_locked)
        if after == 6:
            worker.command("restore")  # queued on the frame where the lock takes priority
        if after == 7:
            worker.configure(away_lock_seconds=0)
        if after == 9:
            worker.command("restore")
        return after + 1, after / 2, np.full_like(room, 211 if after >= 7 else 121)

    def track(tracker, *args):
        return Observation(None, "", face=object() if len(delivered) >= 7 else None)

    monkeypatch.setattr(module.Camera, "next_frame", next_frame)
    monkeypatch.setattr(module.Tracker, "process", track)
    settings = Settings(away_lock_seconds=3, auto_background=False, mirror=False, enabled=False,
                        adapt_background_light=False, fps=60)
    worker = module.Pipeline(settings, frame_sink=lambda image: native.append(image.copy()))
    holder["worker"] = worker
    worker.command("virtual_start")
    if with_background:
        worker.command("use_background", room)
    worker.run()
    assert countdown == [3, 3, 2, 2, 1, 1, None, None, None]
    assert locks == [False] * 6 + [True] * 3
    for stream in (native, delivered):
        assert len(stream) == 10
        assert np.all(stream[5] == 121)
        for image in stream[6:9]:
            np.testing.assert_array_equal(image, locked)
        assert np.all(stream[9] == 211)
    packet = worker.take_packet()
    assert not packet.privacy_locked and not packet.away_locked


def test_reconnect_discards_partial_away_countdown(monkeypatch):
    _, delivered, holder = install_resources(monkeypatch, stop_after=6)

    def next_state(camera, after):
        if len(delivered) == 3:
            return None, (True, 0)
        frame = np.full((120, 160, 3), 120, np.uint8)
        return (after + 1, after, frame), (False, int(after >= 3))

    monkeypatch.setattr(module.Camera, "next_frame_state", next_state)
    worker = module.Pipeline(Settings(away_lock_seconds=3, auto_background=False, fps=60))
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.run()
    packet = worker.take_packet()
    assert len(delivered) == 6 and not packet.privacy_locked and packet.away_remaining == 2


def test_locked_capture_stays_hidden_through_import_settings_and_gestures(monkeypatch):
    from types import SimpleNamespace

    _, delivered, holder = install_resources(monkeypatch, stop_after=15)
    saved = np.full((120, 160, 3), 168, np.uint8)
    sounds = []

    def send(frame):
        if len(delivered) == 0:
            worker.command("use_background", saved)
            worker.configure(enabled=False)
        elif len(delivered) == 1:
            worker.configure(enabled=True)
        elif len(delivered) == 2:
            worker.command("capture")
        elif len(delivered) == 13:
            worker.command("trigger")

    monkeypatch.setattr(module.GestureGate, "update", lambda *args: SimpleNamespace(
        triggered=True, label="Test", progress=1, score=1))
    worker = module.Pipeline(Settings(start_hidden=True, mirror=False, complete_hide=False), frame_sink=send)
    worker.return_sound.connect(lambda: sounds.append(len(delivered)))
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.run()
    assert len(delivered) == 15 and not sounds
    for frame in delivered[1:]:
        np.testing.assert_array_equal(frame, saved)
    assert worker.take_packet().privacy_locked


def test_locked_automatic_capture_switches_to_room_and_allows_one_animated_return(monkeypatch):
    from types import SimpleNamespace

    _, delivered, holder = install_resources(monkeypatch, stop_after=41)
    room = np.full((120, 160, 3), 101, np.uint8)
    sounds = []
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: len(delivered) / 10))

    def camera_frame(camera, after):
        if after == 39:
            worker.command("trigger")
        return after + 1, time.monotonic(), room if after < 36 else np.full_like(room, 231)

    monkeypatch.setattr(module.Camera, "next_frame", camera_frame)
    worker = module.Pipeline(Settings(start_hidden=True, fps=60, mirror=False, debug=True))
    worker.return_sound.connect(lambda: sounds.append(len(delivered)))
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.run()
    packet = worker.take_packet()
    assert len(delivered) == 41 and sounds == [39]
    assert packet.state == "APPEARING" and not packet.privacy_locked
    np.testing.assert_array_equal(packet.saved_background, room)
    np.testing.assert_array_equal(delivered[0], module._privacy_frame(160, 120))
    for output in delivered[35:40]:
        np.testing.assert_array_equal(output, room)
    assert int(delivered[-1][0, 0, 0]) > 101


def test_locked_reconnect_before_first_capture_restarts_acquisition(monkeypatch):
    from types import SimpleNamespace

    _, delivered, holder = install_resources(monkeypatch, stop_after=40)
    room = np.full((120, 160, 3), 120, np.uint8)
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: len(delivered) / 10))

    def camera_frame(camera, after):
        if len(delivered) == 1:
            camera.connection = (True, 1)
            return None
        camera.connection = (False, int(after > 0))
        return after + 1, time.monotonic(), room

    monkeypatch.setattr(module.Camera, "next_frame", camera_frame)
    worker = module.Pipeline(Settings(start_hidden=True, mirror=False, fps=60, debug=True))
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.run()
    packet = worker.take_packet()
    assert packet.privacy_locked and packet.background_ready
    for frame in delivered[:3]:
        np.testing.assert_array_equal(frame, module._privacy_frame(160, 120))
    np.testing.assert_array_equal(packet.saved_background, room)
    np.testing.assert_array_equal(delivered[-1], room)


def test_manual_recapture_never_restores_a_hidden_feed(monkeypatch):
    from types import SimpleNamespace

    _, delivered, holder = install_resources(monkeypatch, stop_after=46)
    saved = np.full((120, 160, 3), 50, np.uint8)
    room = np.full_like(saved, 120)
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: len(delivered) / 10))

    def camera_frame(camera, after):
        if after == 1:
            worker.command("capture")
        return after + 1, time.monotonic(), room if 31 <= after <= 42 else np.full_like(saved, 220)

    monkeypatch.setattr(module.Camera, "next_frame", camera_frame)
    worker = module.Pipeline(Settings(fps=60, mirror=False, segmentation_every=3, auto_background=False))
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.command("use_background", saved)
    worker.command("trigger")  # ordinary gesture mode, independent of the F10 lock
    worker.run()
    assert len(delivered) == 46
    packet = worker.take_packet()
    assert packet.state == "HIDDEN" and not packet.privacy_locked
    np.testing.assert_array_equal(packet.saved_background, room)
    for index, output in enumerate(delivered):
        np.testing.assert_array_equal(output, saved if index < 42 else room)


def test_remembered_background_reaches_both_outputs_from_first_locked_frame(monkeypatch, tmp_path):
    from types import SimpleNamespace

    _, delivered, holder = install_resources(monkeypatch, stop_after=40)
    native = []
    settings = Settings(camera_device_id="usb-a", start_hidden=True, mirror=True, debug=True, fps=60)
    saved = np.full((120, 160, 3), 160, np.uint8)
    saved[:, :20] = 100
    write_background(camera_background_path(tmp_path, settings), saved)
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: len(delivered) / 10))
    worker = module.Pipeline(settings, background_dir=tmp_path, frame_sink=native.append)
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.run()
    packet = worker.take_packet()
    assert packet.privacy_locked and packet.background_ready
    np.testing.assert_array_equal(packet.saved_background, saved)
    assert len(delivered) == len(native) == 40
    for image in delivered + native:
        np.testing.assert_array_equal(image, saved[:, ::-1])


@pytest.mark.parametrize("case", ["missing", "other-device", "bad-png", "wrong-size", "compatibility"])
def test_invalid_remembered_background_keeps_lock_without_rewriting_disk(monkeypatch, tmp_path, case):
    from dataclasses import replace

    _, delivered, holder = install_resources(monkeypatch)
    settings = Settings(camera_device_id="usb-a", start_hidden=True, mirror=False)
    path = camera_background_path(tmp_path, settings)
    if case == "bad-png":
        path.write_bytes(b"invalid")
    elif case != "missing":
        shape = (60, 80, 3) if case == "wrong-size" else (120, 160, 3)
        write_background(path, np.full(shape, 180, np.uint8))
    before = path.read_bytes() if path.exists() else None
    if case == "other-device":
        settings = replace(settings, camera_device_id="usb-b")
    elif case == "compatibility":
        settings = replace(settings, camera_mode="compatibility")
    worker = module.Pipeline(settings, background_dir=tmp_path)
    holder["worker"] = worker
    notices = []
    worker.notice.connect(notices.append)
    worker.command("virtual_start")
    worker.run()
    packet = worker.take_packet()
    assert packet.privacy_locked and not packet.background_ready
    np.testing.assert_array_equal(delivered[0], module._privacy_frame(160, 120))
    if case == "wrong-size":
        assert "80 × 60" in notices[-1] and "160 × 120" in notices[-1]
    assert (path.read_bytes() if path.exists() else None) == before


def test_stored_background_does_not_force_hiding_or_override_manual_choice(monkeypatch, tmp_path):
    _, delivered, holder = install_resources(monkeypatch, stop_after=2)
    settings = Settings(camera_device_id="usb-a", auto_background=False)
    path = camera_background_path(tmp_path, settings)
    saved = np.full((120, 160, 3), 160, np.uint8)
    other = np.full_like(saved, 80)
    write_background(path, saved)
    original = path.read_bytes()

    def send(frame):
        if not delivered:
            worker.command("use_background", other)
            worker.command("hide")

    worker = module.Pipeline(settings, background_dir=tmp_path, frame_sink=send)
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.run()
    np.testing.assert_array_equal(delivered[0][0, 0], [10, 30, 60])
    np.testing.assert_array_equal(delivered[1], other)
    assert path.read_bytes() == original


@pytest.mark.parametrize("approve", [True, False])
def test_scan_is_private_until_reviewed_and_keeps_lock_on_both_outputs(monkeypatch, approve):
    from types import SimpleNamespace

    _, delivered, holder = install_resources(monkeypatch, stop_after=14)
    native, events = [], []
    room = np.full((120, 160, 3), 122, np.uint8)
    session = object()
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: len(delivered) / 10))

    def current_mask(*args):
        mask = np.zeros(room.shape[:2], np.float32)
        x = 10 if len(delivered) < 5 else 100
        mask[:, x:x+50] = 1
        return mask

    def next_frame(camera, after):
        if after == 10:
            packet = worker.take_packet()
            assert packet.scan_preview.ready and packet.scan_preview.session is session
            assert not packet.background_ready and packet.privacy_locked
            if approve:
                worker.command("scan_use", packet.scan_preview)
            else:
                worker.command("scan_cancel", session)
        frame = room.copy()
        frame[current_mask() > 0] = 230
        return after + 1, time.monotonic(), frame

    monkeypatch.setattr(module.Segmenter, "process", current_mask)
    monkeypatch.setattr(module.Camera, "next_frame", next_frame)
    worker = module.Pipeline(Settings(fps=60, start_hidden=True, debug=True, mirror=False,
                                      segmentation_every=3, auto_background=False), frame_sink=native.append)
    holder["worker"] = worker
    worker.scan_finished.connect(lambda *args: events.append(args))
    worker.command("virtual_start")
    worker.command("scan_start", session)
    worker.run()
    assert len(delivered) == len(native) == 14
    placeholder = module._privacy_frame(160, 120)
    for stream in (delivered, native):
        for i, output in enumerate(stream):
            np.testing.assert_array_equal(output, room if i >= 10 and approve else placeholder)
    packet = worker.take_packet()
    assert packet.privacy_locked and packet.background_ready == approve and packet.scan_preview is None
    assert len(events) == int(approve)


def test_disconnect_discards_unapproved_scan_and_keeps_previous_background(monkeypatch):
    _, delivered, holder = install_resources(monkeypatch, stop_after=5)
    saved = np.full((120, 160, 3), 130, np.uint8)
    session = object()
    events = []

    def next_frame(camera, after):
        if after == 1:
            worker.command("scan_start", session)
        if len(delivered) == 2:
            camera.connection = (True, 1)
            return None
        camera.connection = (False, int(after > 1))
        return after + 1, time.monotonic(), np.full_like(saved, 185)

    monkeypatch.setattr(module.Camera, "next_frame", next_frame)
    worker = module.Pipeline(Settings(start_hidden=True))
    worker.scan_finished.connect(lambda *args: events.append(args))
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.command("use_background", saved)
    worker.run()
    assert len(delivered) == 5 and len(events) == 1 and events[0][0] is session
    for frame in delivered:
        np.testing.assert_array_equal(frame, saved)
    assert worker.take_packet().scan_preview is None


@pytest.mark.parametrize("action", ["use", "cancel", "disconnect", "restore"])
def test_motion_recording_locks_and_shares_only_reviewed_frames(monkeypatch, action):
    from types import SimpleNamespace

    _, delivered, holder = install_resources(monkeypatch, stop_after=83)
    native, events = [], []
    session = object()
    old = np.full((120, 160, 3), 85, np.uint8)
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: len(delivered) / 10))

    def next_frame(camera, after):
        n = len(delivered)
        if n == 1:
            worker.command("motion_start", session)
            worker.command("restore")  # lock wins in the same frame
        if n == 15:
            worker.command("trigger")
        if n == 62:
            draft = worker.take_packet().motion_progress
            assert draft.clip is not None and draft.session is session
            if action == "use":
                worker.command("motion_use", draft)
            elif action == "disconnect":
                camera.connection = (True, 1)
                return None
            elif action == "cancel":
                worker.command("motion_cancel", session)
            else:
                worker.command("restore")
        if n == 78 and action == "use":
            packet = worker.take_packet()
            assert packet.motion_active and packet.privacy_locked
            worker.command("motion_stop")
        camera.connection = (False, int(action == "disconnect" and n > 62))
        frame = np.full_like(old, 116)
        frame[40:70, 30:60] = 20 + n * 2
        if n >= 61:
            frame[:] = (24, 219, 201)
        return n + 1, n / 10, frame

    monkeypatch.setattr(module.Camera, "next_frame", next_frame)
    worker = module.Pipeline(Settings(fps=60, mirror=False, debug=True, auto_background=False,
                                      segmentation_every=3, complete_hide=False, adapt_background_light=False),
                             frame_sink=native.append)
    worker._stop.wait = lambda *args: None
    worker.motion_finished.connect(lambda *args: events.append(args))
    holder["worker"] = worker
    worker.command("virtual_start")
    worker.command("use_background", old)
    worker.run()
    assert len(native) == len(delivered) == 83
    assert holder["segmentation_calls"] >= 59
    packet = worker.take_packet()
    assert packet.motion_progress is None and not packet.motion_active
    assert packet.privacy_locked == (action != "restore")
    for stream in (native, delivered):
        for output in stream[1:62]:
            np.testing.assert_array_equal(output, old)
        if action == "use":
            assert len({int(frame[55, 45, 0]) for frame in stream[62:78]}) >= 10
            for frame in stream[62:]:
                np.testing.assert_allclose(frame[0, 0], [116, 116, 116], atol=2)
            for frame in stream[78:]:
                np.testing.assert_array_equal(frame, packet.saved_background)
        elif action == "restore":
            np.testing.assert_array_equal(stream[-1][0, 0], [24, 219, 201])
        else:
            for frame in stream[62:]:
                np.testing.assert_array_equal(frame, old)
    if action != "cancel":
        assert events and events[0][0] is session


def test_stale_motion_preview_cannot_replace_new_recording():
    from animecam.motion import MotionProgress

    background = module.Background()
    worker = module.Pipeline(Settings())
    current = object()
    stale = MotionProgress(object(), "old", 100, object())
    worker._handle_motion(("motion_start", current), background, (160, 120), True, 0)
    worker._handle_motion(("motion_use", stale), background, (160, 120), True, 1)
    assert worker._recorder.session is current
    assert background.image is None and background.motion is None
