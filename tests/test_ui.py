from PySide6.QtWidgets import QApplication

from animecam.ui import MainWindow, apply_theme


def test_product_name_in_main_and_output_windows():
    from animecam import __version__

    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    window = MainWindow(persist=False)
    assert window.windowTitle() == f"Teleportation Cam {__version__}"
    assert window.output_window.windowTitle() == "Teleportation Cam — Hình xuất sạch"
    window.close()


def test_upgrade_preserves_saved_preferences_and_backgrounds(tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings
    import animecam.ui as ui

    def settings(org, name):
        return QSettings(str(tmp_path / f"{org}-{name}.ini"), QSettings.Format.IniFormat)

    monkeypatch.setattr(ui, "QSettings", settings)
    monkeypatch.setattr(ui.QStandardPaths, "writableLocation", lambda location: str(tmp_path))
    legacy = settings("AnimeCamFX", "AnimeCamFX")
    legacy.setValue("start_hidden", True)
    current = ui.user_preferences()
    assert current.value("start_hidden", type=bool)
    current.setValue("start_hidden", False)
    assert not ui.user_preferences().value("start_hidden", type=bool)
    assert legacy.value("start_hidden", type=bool)
    assert ui.background_directory() == tmp_path / "TeleportationCam" / "Teleportation Cam" / "backgrounds"
    old_dir = tmp_path / "AnimeCamFX" / "AnimeCamFX" / "backgrounds"
    old_dir.mkdir(parents=True)
    assert ui.background_directory() == old_dir


def test_controls_update_real_settings_and_camera_controls_are_guarded():
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    window = MainWindow(persist=False)
    assert tuple(window.resolution.currentData()) == (1280, 720)
    assert window.complete_hide.isChecked() and window.settings.complete_hide
    assert window.camera_button.text() == "Bật camera"
    assert window.hide_button.text() == "Ẩn ngay (F10)"
    assert window.quick_disappear.isChecked() and not window.disappear.isEnabled()
    assert window.sound_enabled.isChecked()
    window.glow_slider.setValue(125)
    window.sensitivity.setValue(80)
    window.disappear.setValue(0.65)
    window.appear.setValue(0.9)
    window.quality.setCurrentIndex(1)
    window.enabled.setChecked(False)
    window.mirror.setChecked(False)
    assert window.settings.glow == 1.25
    assert window.settings.sensitivity == 0.8
    assert window.settings.disappear_seconds == 0.65
    assert window.settings.appear_seconds == 0.9
    assert window.settings.segmentation_every == 2
    assert not window.settings.enabled and not window.settings.mirror
    assert window.virtual_button.isEnabled() == window._native_selected()
    assert not window.capture_button.isEnabled()
    assert not window.hide_button.isEnabled()
    window.close()


def test_vietnamese_sound_and_return_controls_update_real_settings():
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    window = MainWindow(persist=False)
    window.quick_disappear.setChecked(False)
    assert not window.settings.quick_disappear and window.disappear.isEnabled()
    window.volume.setValue(45)
    window.sound_enabled.setChecked(False)
    assert window.settings.sound_volume == 0.45 and not window.settings.sound_enabled
    played = []
    window.sound.play = lambda volume, device, path: played.append((volume, device, path))
    window._play_sound()  # disabled: returning from the effect must stay silent
    assert not played
    window._play_sound(preview=True)
    assert played == [(0.45, -1, "")]
    window.close()


def test_automatic_background_and_sound_file_controls_are_wired():
    from types import SimpleNamespace

    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    window = MainWindow(persist=False)
    assert window.auto_background.isChecked() and window.settings.auto_background
    assert window.adapt_background_light.isChecked()
    window.adapt_background_light.setChecked(False)
    assert not window.settings.adapt_background_light
    assert "Goku Instant Transmission" in window.sound_file_label.text()
    assert not window.auto_capture_button.isEnabled()
    window.auto_background.setChecked(False)
    assert not window.settings.auto_background
    window._change(sound_file="C:/test/custom.wav")
    window._default_sound()
    assert window.settings.sound_file == ""
    commands = []
    window.worker = SimpleNamespace(configure=lambda **changes: None, command=commands.append)
    window._command("auto_capture")
    assert window.settings.auto_background and commands == ["auto_capture"]
    window.worker = None
    window.close()


def test_hide_button_locks_without_overwriting_effect_preferences():
    from types import SimpleNamespace

    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    window = MainWindow(persist=False)
    window.enabled.setChecked(False)
    window.complete_hide.setChecked(False)
    commands = []
    window.worker = SimpleNamespace(configure=lambda **changes: None, command=commands.append)
    window._command("hide")
    assert not window.settings.complete_hide and not window.settings.enabled
    assert commands == ["hide"]
    window.worker = None
    window.close()


def test_output_starts_once_and_receives_processed_frames():
    from types import SimpleNamespace
    import numpy as np

    app = QApplication.instance() or QApplication([])
    window = MainWindow(persist=False)
    window.output_backend.setCurrentIndex(window.output_backend.findData("obs"))
    commands = []
    frame = np.zeros((120, 160, 3), np.uint8)
    packet = SimpleNamespace(frame=frame, output=frame, fps=30, inference_ms=1, latency_ms=2,
                             state="VISIBLE", gesture="Test", score=0, progress=0, background="Test",
                             background_ready=False, warning="", virtual=True, frames_sent=1, saved_background=None,
                             reconnecting=False, privacy_locked=False, motion_active=False, away_remaining=None)
    window.worker = SimpleNamespace(command=commands.append, take_packet=lambda: packet)
    window.start_output()
    window.start_output()
    assert commands == ["virtual_start"]
    window._poll()
    window._poll()
    assert not window.video.image.isNull()
    assert "đang bật" in window.virtual_label.text()
    window.worker = None
    window.close()
    app.processEvents()


def test_away_lock_preferences_are_live_and_persist_across_windows(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from PySide6.QtCore import QSettings
    import animecam.ui as ui

    app = QApplication.instance() or QApplication([])
    store = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(ui, "user_preferences", lambda: store)
    monkeypatch.setattr(ui, "background_directory", lambda: tmp_path)
    window = MainWindow()
    changes = []
    window.worker = SimpleNamespace(configure=lambda **kwargs: changes.append(kwargs))
    try:
        assert window.away_lock.currentText() == "Tắt"
        window.away_lock.setCurrentIndex(window.away_lock.findData(5))
        assert changes == [{"away_lock_seconds": 5}]
        assert window.settings.away_lock_seconds == 5
    finally:
        window.worker = None
        window.close()
    reopened = MainWindow()
    assert reopened.away_lock.currentText() == "5 giây"
    reopened.close()
    app.processEvents()


def test_countdown_and_tray_lock_follow_camera_state():
    from types import SimpleNamespace
    import numpy as np
    from animecam.pipeline import Packet

    app = QApplication.instance() or QApplication([])
    window = MainWindow(persist=False)
    frame = np.zeros((120, 160, 3), np.uint8)
    packet = Packet(frame, frame, 30, 1, 2, "VISIBLE", "", 0, 0, "", False, "", False, 0,
                    away_remaining=3)
    commands = []
    assert not window.tray_lock.isEnabled()
    window.worker = SimpleNamespace(take_packet=lambda: packet, command=commands.append)
    try:
        window._set_running(True)
        window._poll()
        assert window.state_label.text() == "Tự khóa ẩn sau 3 giây"
        window.tray_lock.trigger()
        assert commands == ["hide"]
        packet.away_remaining = None
        packet.privacy_locked = packet.away_locked = True
        packet.state = "HIDDEN"
        window._poll()
        assert window.state_label.text() == "Đã tự khóa ẩn"
        assert not window.tray_lock.isEnabled() and window.restore_button.isEnabled()
        window._set_running(False)
        assert window.state_label.text() == "Camera đang tắt"
    finally:
        window.worker = None
        window.close()
        app.processEvents()


def test_start_hidden_and_locked_controls_follow_background_availability():
    from types import SimpleNamespace

    import numpy as np

    from animecam.pipeline import Packet

    app = QApplication.instance() or QApplication([])
    window = MainWindow(persist=False)
    assert not window.settings.start_hidden
    window.start_hidden.setChecked(True)
    assert window.settings.start_hidden
    frame = np.zeros((120, 160, 3), np.uint8)
    packet = Packet(frame, frame, 30, 1, 2, "HIDDEN", "Gesture", 0.7, 0, "", False, "", False, 0,
                    privacy_locked=True)
    window.worker = SimpleNamespace(take_packet=lambda: packet)
    try:
        window._set_running(True)
        window._poll()
        assert window.state_label.text() == "Đã khóa ẩn"
        assert "F8" in window.gesture_label.text() and window.progress.value() == 0
        assert window.restore_button.isEnabled() and not window.teleport_button.isEnabled()
        packet.background_ready = True
        window._poll()
        assert window.teleport_button.isEnabled() and "Hiện lại" in window.teleport_button.text()
        packet.privacy_locked = False
        packet.state = "VISIBLE"
        window._poll()
        assert window.gesture_label.text() == "Gesture" and window.progress.value() == 70
        assert "Dịch chuyển" in window.teleport_button.text()
    finally:
        window.worker = None
        window.close()
        app.processEvents()


def test_startup_checkbox_is_explicit_and_uses_the_windows_integration(monkeypatch):
    import animecam.ui as module

    app = QApplication.instance() or QApplication([])
    writes = []
    monkeypatch.setattr(module, "startup_enabled", lambda: False)
    monkeypatch.setattr(module, "set_startup", writes.append)
    window = MainWindow(persist=False)
    assert not window.startup.isChecked() and not writes
    window.startup.setChecked(True)
    window.startup.setChecked(False)
    assert writes == [True, False]
    window.close()
    app.processEvents()


def test_mac_permission_resumes_pending_virtual_camera_after_user_grants_access(monkeypatch):
    import animecam.ui as module

    app = QApplication.instance() or QApplication([])
    permission = 0
    requests, launches = [], []
    monkeypatch.setattr(module, "mac_camera_permission", lambda: permission)
    monkeypatch.setattr(module, "request_mac_camera_permission", lambda: requests.append(True))
    window = MainWindow(persist=False)
    monkeypatch.setattr(window, "_start_camera", lambda *, with_virtual=False: launches.append(with_virtual))
    try:
        assert not window._allow_mac_camera(with_virtual=False)
        assert not window._allow_mac_camera(with_virtual=True)
        assert requests == [True] and not launches and not window.camera_button.isEnabled()
        permission = 1
        window._poll_mac_permission()
        assert launches == [True] and window.camera_button.isEnabled()
        assert not window.permission_timer.isActive()
    finally:
        window.close()
        app.processEvents()


def test_windows_output_arms_without_camera_and_releases_automatic_capture(monkeypatch):
    from types import SimpleNamespace

    import animecam.ui as module

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(module, "windows_camera_supported", lambda: True)
    window = MainWindow(persist=False)
    output = window.windows_output
    demand = False
    events = []

    def toggle():
        events.append("start")
        window.worker = SimpleNamespace(stop=lambda: events.append("stop"))

    monkeypatch.setattr(window, "_toggle_camera", toggle)
    monkeypatch.setattr(output, "start", lambda: setattr(output, "_handle", 1))
    monkeypatch.setattr(output, "demand", lambda: demand)
    monkeypatch.setattr(output, "close", lambda: setattr(output, "_handle", None))
    monkeypatch.setattr(output, "set_forwarding", lambda enabled: None)
    try:
        window.virtual_button.click()
        assert output.active and window.worker is None and not events
        demand = True
        window._poll_windows_output()
        window._poll_windows_output()
        assert events == ["start"]
        demand = False
        window._poll_windows_output()
        assert events == ["start", "stop"]
    finally:
        window.worker = None
        window.close()
        app.processEvents()


def test_shared_camera_mode_does_not_renegotiate_physical_size_and_idle_ui_opens_no_camera(monkeypatch):
    import animecam.ui as module
    import sys

    app = QApplication.instance() or QApplication([])
    opened = []
    monkeypatch.setattr(module, "Pipeline", lambda *args: opened.append(args))
    window = MainWindow(persist=False)
    assert not opened and window.worker is None
    assert window.settings.camera_mode == "shared"
    assert not window.resolution.isEnabled() and not window.fps_spin.isEnabled()
    compatibility = window.camera_mode.findData("compatibility")
    if sys.platform == "darwin":
        assert compatibility == -1
    else:
        window.camera_mode.setCurrentIndex(compatibility)
        assert window.settings.camera_mode == "compatibility"
        assert window.resolution.isEnabled() and window.fps_spin.isEnabled()
    assert not opened
    window.close()
    app.processEvents()


def test_named_webcam_selection_survives_reordering_and_missing_device(monkeypatch):
    import animecam.ui as module
    from animecam.shared_camera import CameraDevice

    app = QApplication.instance() or QApplication([])
    devices = [CameraDevice("a", "Camera USB"), CameraDevice("b", "Camera USB")]
    monkeypatch.setattr(MainWindow, "_named_cameras", lambda self: self.settings.camera_mode == "shared")
    monkeypatch.setattr(module, "list_cameras", lambda: devices)
    window = MainWindow(persist=False)
    try:
        assert window.camera_combo.itemText(0) != window.camera_combo.itemText(1)
        window.camera_combo.setCurrentIndex(1)
        assert window.settings.camera_device_id == "b"
        devices[:] = [devices[0]]
        window._refresh_camera_devices()
        assert window.camera_combo.currentData() == "b"
        assert "đã ngắt" in window.camera_combo.currentText()
        devices.insert(0, CameraDevice("b", "Camera USB"))
        window._refresh_camera_devices()
        assert window.camera_combo.currentIndex() == 0
        assert window.camera_combo.currentData() == "b"
    finally:
        window.close()
        app.processEvents()


def test_background_window_shows_only_saved_image_and_clears_when_invalidated():
    from types import SimpleNamespace
    import numpy as np

    from animecam.pipeline import Packet

    app = QApplication.instance() or QApplication([])
    window = MainWindow(persist=False)
    frame = np.full((120, 160, 3), 200, np.uint8)
    saved = np.full_like(frame, 40)
    saved[:, -1] = 70
    packet = Packet(frame, frame, 30, 1, 2, "VISIBLE", "", 0, 0, "", True, "", False, 0, saved)
    window.worker = SimpleNamespace(take_packet=lambda: packet)
    try:
        assert not window.view_background_button.isEnabled()
        window._poll()
        window.view_background_button.click()
        assert window.background_window.isVisible()
        assert window.background_view.image.pixelColor(0, 0).red() == 70  # mirrored saved image
        assert window.video.image.pixelColor(0, 0).red() == 200

        packet.saved_background = np.full_like(frame, 80)
        window._poll()
        assert window.background_view.image.pixelColor(0, 0).red() == 80

        packet.saved_background = None
        packet.background_ready = False
        window._poll()
        assert window.background_view.image.isNull()
        assert window.background_window.isVisible()
        assert not window.save_background_button.isEnabled()
        assert window.open_background_button.isEnabled()
    finally:
        window.worker = None
        window.close()
        app.processEvents()


def test_open_png_previews_first_and_applies_only_on_confirmation(monkeypatch, tmp_path):
    from types import SimpleNamespace

    import numpy as np

    import animecam.ui as module
    from animecam.background_file import write_background

    app = QApplication.instance() or QApplication([])
    window = MainWindow(persist=False)
    png = tmp_path / "nền.png"
    write_background(png, np.full((120, 160, 3), 80, np.uint8))
    commands = []
    window.worker = SimpleNamespace(command=lambda *args: commands.append(args) or True)
    window._background_input_ready = True
    monkeypatch.setattr(module.QFileDialog, "getOpenFileName", lambda *args: (str(png), "Ảnh PNG (*.png)"))
    try:
        window._show_background()
        window.open_background_button.click()
        assert not commands and window.saved_background is None
        assert window.background_view.image.pixelColor(0, 0).red() == 80
        window.use_background_button.click()
        assert len(commands) == 1 and commands[0][0] == "use_background"
        np.testing.assert_array_equal(commands[0][1], 80)
    finally:
        window.worker = None
        window.close()
        app.processEvents()


def test_remember_preview_and_forget_are_explicit_and_do_not_change_live_output(monkeypatch, tmp_path):
    from types import SimpleNamespace

    import numpy as np

    import animecam.ui as module
    from animecam.background_file import camera_background_path, read_background
    from animecam.shared_camera import CameraDevice

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(module, "list_cameras", lambda: [CameraDevice("a", "USB"), CameraDevice("b", "USB")])
    monkeypatch.setattr(MainWindow, "_named_cameras", lambda self: True)
    window = MainWindow(persist=False)
    window._background_dir = tmp_path / "nền"
    saved = np.full((120, 160, 3), 105, np.uint8)
    current = np.full_like(saved, 210)
    path = camera_background_path(window._background_dir, window.settings)
    window.worker = SimpleNamespace(take_packet=lambda: None)
    window._background_input_ready = True
    window.saved_background = saved
    try:
        window._show_background()
        assert not path.exists() and not window.forget_button.isVisible()
        window.remember_button.click()
        np.testing.assert_array_equal(read_background(path), saved)
        assert window.forget_button.isVisible()
        window.saved_background = current
        window._refresh_background_preview()
        window.recall_button.click()
        assert window.background_view.image.pixelColor(0, 0).red() == 105
        assert window.saved_background is current and not window.remember_button.isEnabled()
        window.forget_button.click()
        assert not path.exists() and window.saved_background is current
        assert window.background_view.image.pixelColor(0, 0).red() == 210

        window._show_background()
        window.remember_button.click()
        np.testing.assert_array_equal(read_background(path), current)
        window.worker = None
        window._background_input_ready = False
        window.saved_background = None
        window._sync_idle_background()
        assert "Đã nhớ" in window.background_label.text()
        window.view_background_button.click()
        assert window.background_view.image.pixelColor(0, 0).red() == 210
        assert not window.open_background_button.isVisible()
        window.camera_combo.setCurrentIndex(1)
        assert not window.background_window.isVisible() and not window.view_background_button.isEnabled()
        window.camera_combo.setCurrentIndex(0)
        window.view_background_button.click()
        window.forget_button.click()
        assert not path.exists() and not window.view_background_button.isEnabled()
    finally:
        window.worker = None
        window.close()
        app.processEvents()


def test_room_scan_dialog_requires_review_supports_retry_and_cancels_on_close():
    from types import SimpleNamespace

    import numpy as np

    from animecam.pipeline import Packet
    from animecam.room_scan import ScanPreview

    app = QApplication.instance() or QApplication([])
    window = MainWindow(persist=False)
    calls = []
    frame = np.full((120, 160, 3), 120, np.uint8)
    packet = Packet(frame, frame, 30, 1, 2, "HIDDEN", "", 0, 0, "", False, "", False, 0, privacy_locked=True)
    window.worker = SimpleNamespace(take_packet=lambda: packet, command=lambda *args: calls.append(args))
    try:
        window._poll()
        window.scan_button.click()
        dialog = window.scan_window
        session = dialog.session
        assert dialog.isVisible() and calls == [("scan_start", session)]
        packet.scan_preview = ScanPreview(session, frame, 0.95, "Vùng thiếu")
        window._poll()
        assert dialog.progress.value() == 95 and not dialog.apply_button.isEnabled()
        assert not window.capture_button.isEnabled() and not window.teleport_button.isEnabled()
        dialog.fill.click()
        assert calls[-1] == ("scan_fill", session)
        packet.scan_preview = ScanPreview(session, frame, 0.95, "Kiểm tra", ready=True, filled=True)
        window._poll()
        assert dialog.apply_button.isEnabled()
        dialog.retry.click()
        window._poll()
        assert dialog.session is not session and not dialog.apply_button.isEnabled()
        new = dialog.session
        packet.scan_preview = ScanPreview(new, frame, 1, "Xong", ready=True)
        window._poll()
        dialog.apply_button.click()
        assert calls[-1] == ("scan_use", packet.scan_preview)
        dialog.complete(new, "Đã dùng nền vừa quét.")
        assert not dialog.isVisible() and dialog.view.image.isNull()
        window.scan_button.click()
        session = dialog.session
        dialog.reject()
        assert calls[-1] == ("scan_cancel", session)
    finally:
        window.worker = None
        window.close()
        app.processEvents()


def test_scan_selection_respects_mirroring_and_black_bars():
    import numpy as np
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from animecam.ui import ScanView

    view = ScanView()
    view.resize(400, 300)
    view.set_frame(np.zeros((100, 200, 3), np.uint8))
    view.set_editable(True)
    view.mirror = True
    bounds = []
    view.selected.connect(bounds.append)
    for y in (10, 50):
        QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=QPoint(40, y))
        QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=QPoint(119, 149))
    assert len(bounds) == 1
    np.testing.assert_allclose(bounds[0], (0.7, 0, 0.9, 0.5))
    view.close()


def test_motion_dialog_starts_only_on_click_and_reviews_before_apply():
    from types import SimpleNamespace

    import cv2
    import numpy as np

    from animecam.motion import MotionProgress, RoomLoop
    from animecam.pipeline import Packet

    app = QApplication.instance() or QApplication([])
    window = MainWindow(persist=False)
    calls = []
    frame = np.full((120, 160, 3), 100, np.uint8)
    packet = Packet(frame, frame, 30, 1, 2, "VISIBLE", "", 0, 0, "", False, "", False, 0)
    window.worker = SimpleNamespace(take_packet=lambda: packet, command=lambda *args: calls.append(args))
    dialog = window.motion_window
    try:
        window._poll()
        window.motion_button.click()
        assert dialog.isVisible() and not calls and not dialog.view.isVisible()
        dialog.record.click()
        session = dialog.session
        assert calls == [("motion_start", session)]
        packet.motion_progress = MotionProgress(session, "Đang ghi", 52)
        window._poll()
        assert dialog.progress.value() == 52
        assert not window.scan_button.isEnabled() and not dialog.apply_button.isVisible()
        clip = RoomLoop((160, 120), [(i / 10, cv2.imencode(".jpg", frame + i)[1]) for i in range(50)])
        packet.motion_progress = MotionProgress(session, "Xem lại", 100, clip)
        window._poll()
        assert dialog.timer.isActive() and len(calls) == 1
        dialog.timeline.setValue(35)
        assert not dialog.timer.isActive() and dialog.view.image.pixelColor(0, 0).red() == 135
        dialog.play.click()
        assert dialog.timer.isActive()
        dialog.apply_button.click()
        assert calls[-1] == ("motion_use", packet.motion_progress)
        dialog.complete(session, "Đã dùng nền động.")
        assert not dialog.isVisible() and not dialog.timer.isActive()
        assert dialog.player is None and dialog.preview is None and dialog.view.image.isNull()
        packet.motion_active = True
        packet.motion_progress = None
        window._poll()
        window.motion_button.click()
        assert dialog.still.isVisible()
        dialog.still.click()
        assert calls[-1] == ("motion_stop",)
        window.motion_button.click()
        dialog.record.click()
        session = dialog.session
        dialog.reject()
        assert calls[-1] == ("motion_cancel", session)
    finally:
        window.worker = None
        window.close()
        app.processEvents()
