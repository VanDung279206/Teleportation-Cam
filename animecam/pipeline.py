"""QThread pipeline; UI polls a single packet and never queues video signals."""
from dataclasses import dataclass, replace
from collections.abc import Callable
import logging
import threading
import time

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal

from animecam.away_lock import AwayLock
from animecam.background import Background
from animecam.background_file import camera_background_path, read_background
from animecam.camera import Camera
from animecam.config import Settings
from animecam.effects import InstantTransmission
from animecam.effects.base import Effect
from animecam.lighting import BackgroundLighting
from animecam.models import model_paths
from animecam.motion import LoopPlayer, MotionProgress, RoomRecorder
from animecam.room_scan import RoomScan, ScanPreview
from animecam.segmentation import Segmenter
from animecam.tracking import GestureGate, Tracker, draw_debug
from animecam.virtual_camera import VirtualCamera

log = logging.getLogger(__name__)


@dataclass
class Packet:
    frame: np.ndarray
    output: np.ndarray
    fps: float
    inference_ms: float
    latency_ms: float
    state: str
    gesture: str
    progress: float
    score: float
    background: str
    background_ready: bool
    warning: str
    virtual: bool
    frames_sent: int
    saved_background: np.ndarray | None = None
    reconnecting: bool = False
    privacy_locked: bool = False
    scan_preview: ScanPreview | None = None
    motion_progress: MotionProgress | None = None
    motion_active: bool = False
    away_remaining: int | None = None
    away_locked: bool = False


def _privacy_frame(width, height):
    """Neutral output before a background exists. Never used as a saved image."""
    image = np.full((height, width, 3), (42, 35, 30), np.uint8)
    x, y = width // 2, height // 2
    r = max(2, min(width, height) // 32)
    color = (172, 159, 145)
    cv2.ellipse(image, (x, y), (r, r), 0, 180, 360, color, max(1, r // 4), cv2.LINE_AA)
    cv2.rectangle(image, (x - r * 3 // 2, y), (x + r * 3 // 2, y + 2 * r), color, -1)
    cv2.circle(image, (x, y + r), max(1, r // 4), (42, 35, 30), -1, cv2.LINE_AA)
    return image


class Pipeline(QThread):
    error = Signal(str)
    notice = Signal(str)
    virtual_status = Signal(bool, str)
    return_sound = Signal()
    background_file_status = Signal(str)
    scan_finished = Signal(object, str)
    motion_finished = Signal(object, str)

    def __init__(self, settings: Settings, parent=None, effect_factory: Callable[[], Effect] = InstantTransmission,
                 *, frame_sink=None, background_dir=None):
        super().__init__(parent)
        self._settings = settings
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._commands = []
        self._hide_requested = False
        self._packet = None
        self._effect_factory = effect_factory
        self._frame_sink = frame_sink
        self._background_path = camera_background_path(background_dir, settings)
        self._virtual_command = None
        self._scan_request = None
        self._scan = None
        self._motion_request = None
        self._recorder = None
        self._motion_started = 0.0

    def configure(self, **changes):
        with self._lock:
            self._settings = replace(self._settings, **changes)

    def command(self, name, image=None):
        if name in ("virtual_start", "virtual_stop"):
            with self._lock:
                self._virtual_command = name
            return
        with self._lock:
            if name in ("motion_start", "motion_cancel", "motion_use", "motion_stop"):
                self._motion_request = (name, image)
                return True
            if name in ("scan_start", "scan_cancel", "scan_fill", "scan_use", "scan_region"):
                self._scan_request = (name, image)
                return True
            # F10 must still work if ordinary commands have filled the queue.
            if name == "hide":
                self._hide_requested = True
                return True
            if len(self._commands) < 16:
                self._commands.append((name, image))
                return True
        self.notice.emit("Có nhiều thao tác đang chờ. Vui lòng đợi xử lý.")
        return False

    def _take_commands(self):
        with self._lock:
            commands, self._commands = self._commands, []
            hide, self._hide_requested = self._hide_requested, False
        return hide, commands

    def stop(self):
        self._stop.set()

    def take_packet(self):
        with self._lock:
            packet, self._packet = self._packet, None
        return packet

    def _take_scan_request(self):
        with self._lock:
            request, self._scan_request = self._scan_request, None
        return request

    def _take_motion_request(self):
        with self._lock:
            request, self._motion_request = self._motion_request, None
        return request

    def _finish_motion(self, message):
        if self._recorder is not None:
            session, self._recorder = self._recorder.session, None
            self.motion_finished.emit(session, message)

    def _handle_motion(self, request, background, size, available, now):
        command, value = request
        if command == "motion_start":
            if self._scan is not None or not available:
                self.motion_finished.emit(value, "Hoàn tất quét nền hoặc bật lại webcam trước khi ghi.")
                return False
            background.pause_capture()
            self._recorder = RoomRecorder(value, size)
            return True
        if command == "motion_stop" and background.motion is not None:
            background.use_image(background.image, "Đang dùng nền tĩnh")
            self.notice.emit("Đã chuyển sang nền tĩnh.")
        if self._recorder is None:
            return False
        if command == "motion_cancel":
            self._recorder = None
        elif command == "motion_use" and self._recorder.progress is value and value.clip is not None:
            player = LoopPlayer(value.clip)
            poster = player.render(0).copy()
            poster.flags.writeable = False
            background.use_image(poster, "Đang dùng nền động", motion=player)
            self._motion_started = now
            self._finish_motion("Đã dùng nền động. Camera vẫn đang khóa ẩn.")
        return False

    def _interrupt_acquisition(self):
        motion = self._take_motion_request()
        self._finish_motion("Webcam đã thay đổi. Hãy ghi lại nền động.")
        if motion and motion[0] == "motion_start":
            self.motion_finished.emit(motion[1], "Webcam đã thay đổi. Hãy ghi lại nền động.")
        request = self._take_scan_request()
        message = "Webcam đã thay đổi. Hãy quét lại nền."
        if self._scan is not None:
            self.scan_finished.emit(self._scan.session, message)
            self._scan = None
        if request and request[0] == "scan_start":
            self.scan_finished.emit(request[1], message)

    def _handle_scan_request(self, request, background, size, available):
        command, value = request
        if command == "scan_cancel":
            self._scan = None
        elif command == "scan_start":
            self._scan = None
            if not available or self._recorder is not None:
                self.scan_finished.emit(value, "Hãy bật lại webcam trước khi quét.")
                return
            background.pause_capture()
            self._scan = RoomScan(value, size)
        elif self._scan is not None and command == "scan_fill" and self._scan.session is value:
            self._scan.fill()
        elif self._scan is not None and command == "scan_region" and self._scan.preview is value[0]:
            self._scan.rescan(value[1])
        elif self._scan is not None and command == "scan_use" and self._scan.preview is value and value.ready:
            background.use_image(self._scan.result(value), "Đang dùng nền vừa quét")
            self._scan = None
            self.scan_finished.emit(value.session, "Đã dùng nền vừa quét.")

    def _prepare_background(self, background, size, auto):
        # Only the initial frame of a new camera session can load a stored image.
        # A later reconnect or format change must not replace the active background.
        if self._background_path is not None:
            try:
                image = read_background(self._background_path, expected_size=size)
            except FileNotFoundError:
                pass
            except (OSError, ValueError) as exc:
                self.notice.emit(str(exc) if isinstance(exc, ValueError) else "Không đọc được nền đã lưu.")
                return
            else:
                background.use_image(image, "Đang dùng nền đã lưu")
                self.notice.emit("Đã nạp nền của webcam này.")
                return
        self.notice.emit("Webcam đã bật. Rời khung hình để tự chụp nền trống." if auto
                         else "Webcam đã bật. Hãy chụp nền trống để bật dịch chuyển.")

    def _trigger_effect(self, effect, now, ready, settings):
        returning = effect.state.value == "HIDDEN"
        accepted = effect.trigger(now, ready, quick_exit=settings.quick_disappear)
        if accepted and returning and settings.sound_enabled:
            self.return_sound.emit()
        return accepted

    def _sync_virtual(self, virtual, size, fps):
        with self._lock:
            command = self._virtual_command
            if command == "virtual_start" and size is None:
                return
            self._virtual_command = None
        if command == "virtual_start":
            try:
                device = virtual.start(*size, fps)
                self.virtual_status.emit(True, f"Đã kết nối {device}; đang chờ hình đầu tiên")
            except Exception as exc:
                self.error.emit(str(exc))
                self.virtual_status.emit(False, "Chưa dùng được camera ảo")
        elif command == "virtual_stop":
            virtual.stop()
            self.virtual_status.emit(False, "Camera ảo đã dừng")

    def _send_output(self, output, virtual):
        if self._frame_sink is not None:
            self._frame_sink(output)
        if virtual.active:
            try:
                virtual.send(output)
            except Exception as exc:
                virtual.stop()
                self.virtual_status.emit(False, "Đã dừng camera ảo do lỗi truyền hình")
                self.error.emit(f"Không gửi được hình tới camera ảo. Chi tiết: {exc}")

    def run(self):
        camera = tracker = segmenter = None
        virtual = VirtualCamera()
        try:
            with self._lock:
                settings = self._settings
            cv2.setNumThreads(2)
            self.notice.emit("Đang chuẩn bị camera…")
            paths = model_paths()
            tracker = Tracker(paths)
            segmenter = Segmenter(paths["selfie_segmenter.tflite"])
            if self._stop.is_set():
                return
            camera = Camera(settings)
            camera.open()
            background, effect, gate = Background(), self._effect_factory(), GestureGate()
            privacy_locked = settings.start_hidden
            away = AwayLock()
            away_locked = False
            placeholder = None
            if privacy_locked:
                effect.hide(True)  # The privacy frame is available even before capture.
            lighting = BackgroundLighting()
            sequence, index, timestamp = 0, 0, -1
            mask = None
            fps, previous_finish = 0.0, None
            start = time.monotonic()
            last_frame = start
            output_size = None
            source_size = None
            background_reset_pending = False
            previous_enabled = settings.enabled
            observation = None
            waiting = False
            generation = 0
            waiting_frame = None
            while not self._stop.is_set():
                item, (reconnecting, current_generation) = camera.next_frame_state(sequence)
                if self._stop.is_set():
                    break
                if reconnecting:
                    away.reset()
                    self._interrupt_acquisition()
                    self._sync_virtual(virtual, output_size, settings.fps)
                    if not waiting:
                        waiting = True
                        lighting.pause()
                        self.notice.emit("Mất kết nối webcam. Đang chờ thiết bị đã chọn…")
                        if effect.state.value != "VISIBLE":
                            effect.hide(background.image is not None)
                        if output_size:
                            w, h = output_size
                            if effect.state.value == "HIDDEN":
                                waiting_frame = lighting.image(background.image)
                            if waiting_frame is None and privacy_locked:
                                waiting_frame = _privacy_frame(w, h)
                            if waiting_frame is None:
                                waiting_frame = np.zeros((h, w, 3), dtype=np.uint8)
                            if settings.mirror:
                                waiting_frame = cv2.flip(waiting_frame, 1)
                    if waiting_frame is not None:
                        self._send_output(waiting_frame, virtual)
                        with self._lock:
                            self._packet = Packet(
                                waiting_frame, waiting_frame, 0, 0, 0, effect.state.value,
                                "Đang chờ webcam", 0, 0, "Sẽ chụp lại nền sau khi kết nối.",
                                False, "", virtual.active, virtual.frames_sent, reconnecting=True,
                                privacy_locked=privacy_locked,
                                away_locked=away_locked,
                            )
                    continue
                if item is None:
                    if time.monotonic() - last_frame > 6:
                        raise RuntimeError("Không nhận được hình webcam trong 6 giây")
                    continue
                sequence, captured, frame = item
                last_frame = time.monotonic()
                with self._lock:
                    settings = self._settings
                h, w = frame.shape[:2]
                if output_size is None:
                    output_size = (w, h)
                    source_size = (w, h)
                    self._prepare_background(background, source_size, settings.auto_background)
                elif current_generation != generation or source_size != (w, h):
                    away.reset()
                    self._interrupt_acquisition()
                    if settings.camera_mode != "shared":
                        raise RuntimeError("Webcam đã đổi độ phân giải. Hãy bật lại camera và chụp lại nền.")
                    # A controlling app may change the physical camera format.
                    # Keep the virtual stream dimensions stable and invalidate
                    # acquisition geometry. Never reveal the live feed if hidden.
                    source_size = (w, h)
                    background.motion = None
                    background_reset_pending = True
                    mask, observation = None, None
                    gate.require_release()
                    if current_generation != generation:
                        if effect.state.value != "VISIBLE":
                            effect.hide(background.image is not None)
                        fps, previous_finish = 0.0, None
                        self.notice.emit("Đã kết nối lại webcam. Hãy chụp lại nền.")
                    else:
                        self.notice.emit("Camera đã đổi định dạng; cần chụp lại nền.")
                waiting = False
                waiting_frame = None
                generation = current_generation
                self._sync_virtual(virtual, output_size, settings.fps)
                if (w, h) != output_size:
                    frame = cv2.resize(frame, output_size)
                    w, h = output_size
                if background_reset_pending and (effect.state.value == "VISIBLE" or background.image is None):
                    background = Background()
                    background_reset_pending = False
                elif background_reset_pending:
                    background.warning = "Camera đổi định dạng hoặc kết nối lại. Chụp lại nền sau khi hiện lại."
                now = time.monotonic()
                processing_started = now
                motion_request = self._take_motion_request()
                recording_started = False
                if motion_request:
                    recording_started = self._handle_motion(motion_request, background, output_size,
                                                            not background_reset_pending and source_size == output_size, now)
                    gate.require_release()
                    if recording_started:
                        privacy_locked = True
                        effect.hide(True)
                scan_request = self._take_scan_request()
                if scan_request:
                    self._handle_scan_request(scan_request, background, output_size,
                                              not background_reset_pending and source_size == output_size)
                    gate.require_release()
                timestamp = max(timestamp + 1, int((now - start) * 1000))
                small_w = min(w, settings.inference_width)
                small_h = max(1, round(h * small_w / w))
                rgb = cv2.cvtColor(cv2.resize(frame, (small_w, small_h)), cv2.COLOR_BGR2RGB)
                ai_started = time.monotonic()
                if effect.state.value in ("DISAPPEARING", "APPEARING") and observation is not None:
                    # Gestures cannot toggle mid-transition. Keep segmentation
                    # live, but spend this short interval on VFX instead of hands.
                    observation = replace(observation, score=None, reason="Nhận diện sẽ tiếp tục sau hiệu ứng")
                else:
                    observation = tracker.process(rgb, timestamp, settings.sensitivity)
                # New masks every frame by default. Economy mode is explicit.
                mask_fresh = (mask is None or index % settings.segmentation_every == 0 or background.pending
                              or self._scan is not None
                              or (self._recorder is not None and self._recorder.recording)
                              or (settings.auto_background and background.auto_armed))
                if mask_fresh:
                    seg_rgb = cv2.resize(rgb, (256, 144))
                    mask = segmenter.process(seg_rgb, timestamp, (w, h))
                inference_ms = (time.monotonic() - ai_started) * 1000
                now = time.monotonic()
                if previous_enabled != settings.enabled:
                    if not privacy_locked:
                        effect.restore()
                    gate.reset()
                    previous_enabled = settings.enabled
                status = gate.update(observation.score, now)
                captured_background = False
                person_detected = bool(observation.hands) or observation.face is not None
                if self._recorder is not None:
                    self._recorder.update(frame, mask, observation, captured)
                elif self._scan is not None:
                    if effect.state.value in ("VISIBLE", "HIDDEN"):
                        self._scan.update(frame, mask, observation, now)
                elif not background_reset_pending:
                    background.update_auto(
                        frame, mask, now, person_detected,
                        enabled=settings.auto_background and effect.state.value not in ("DISAPPEARING", "APPEARING"),
                        fresh=mask_fresh,
                    )
                    captured_background = background.update_capture(frame, mask, now, person_detected)
                if captured_background:
                    gate.reset()
                    self.notice.emit("Đã chụp nền trống")
                hide, commands = self._take_commands()
                if privacy_locked or hide or effect.state.value != "VISIBLE":
                    away.reset()
                elif away.update(settings.away_lock_seconds, captured, mask, tracked=person_detected, fresh=mask_fresh):
                    # Use the same priority as F10 before either virtual output is sent.
                    hide = True
                    away_locked = True
                suppress_gesture = (captured_background or hide or self._scan is not None or scan_request is not None
                                    or self._recorder is not None or motion_request is not None)
                if hide:
                    privacy_locked = True
                    effect.hide(True)
                    gate.require_release()
                for command, image in commands:
                    if motion_request and command == "trigger":
                        continue
                    if self._recorder is not None:
                        if command != "restore" or recording_started or hide:
                            continue
                        self._finish_motion("Đã hủy ghi nền động.")
                    if self._scan is not None and command not in ("hide", "restore"):
                        self.notice.emit("Hoàn tất hoặc hủy quét nền trước.")
                        continue
                    if hide and command in ("restore", "trigger"):
                        continue  # F10 wins over conflicting commands for the same frame.
                    if command == "capture":
                        suppress_gesture = True
                        if effect.state.value != "VISIBLE":
                            effect.hide(background.image is not None)
                        gate.require_release()
                        background.request(now)
                    elif command == "auto_capture":
                        suppress_gesture = True
                        background.arm_auto()
                        self.configure(auto_background=True)
                    elif command == "use_background":
                        if (image is None or image.dtype != np.uint8 or image.shape != frame.shape or
                                (w, h) != source_size):
                            self.background_file_status.emit(
                                f"Ảnh nền cần khớp khung hình {source_size[0]} × {source_size[1]}. "
                                "Nếu camera vừa đổi kích thước, hãy bật lại camera.",
                            )
                            continue
                        suppress_gesture = True
                        background.use_image(image, "Đang dùng ảnh nền PNG")
                        background_reset_pending = False
                        lighting.reset()
                        gate.require_release()
                        self.background_file_status.emit("Đã dùng ảnh nền PNG.")
                    elif command == "restore":
                        suppress_gesture = True
                        privacy_locked = False
                        effect.restore()
                        # Manual recovery still requires a neutral pose before rearm.
                        gate.require_release()
                    elif command == "trigger":
                        suppress_gesture = True
                        if not settings.enabled:
                            self.notice.emit("Hãy bật hiệu ứng dịch chuyển trước")
                        elif self._trigger_effect(effect, now, background.image is not None and not background.pending, settings):
                            privacy_locked = False
                            gate.require_release()
                        else:
                            self.notice.emit("Hãy chụp nền trống trước hoặc chờ hiệu ứng kết thúc")
                if status.triggered and not privacy_locked and not suppress_gesture and settings.enabled and not background.pending:
                    if not self._trigger_effect(effect, now, background.image is not None, settings):
                        if background.image is None:
                            self.notice.emit("Đã nhận cử chỉ; hãy chụp nền trống để dịch chuyển")
                if index % 10 == 0 and not background_reset_pending:
                    background.check_drift(frame, mask)
                if not settings.adapt_background_light or effect.state.value == "VISIBLE":
                    lighting.reset()
                elif effect.state.value == "HIDDEN" and mask_fresh and not background_reset_pending and not background.pending:
                    lighting.update(background.image, frame, mask, now)
                saved = lighting.image(background.image)
                if background.motion is not None and effect.state.value != "VISIBLE":
                    saved = lighting.adjust_motion(background.motion.render(now - self._motion_started))
                if privacy_locked:
                    # Keep the raw frame out of the renderer, even with effects disabled.
                    if saved is None and placeholder is None:
                        placeholder = _privacy_frame(w, h)
                    output = saved.copy() if saved is not None else placeholder.copy()
                else:
                    render_settings = replace(settings, complete_hide=True) if background.motion is not None else settings
                    output = effect.render(frame, mask, saved, now, render_settings)
                if settings.mirror:
                    output = cv2.flip(output, 1)
                if effect.state.value != "VISIBLE":
                    away.reset()
                if not privacy_locked:
                    away_locked = False
                self._send_output(output, virtual)
                # Debug overlays are preview-only, never sent to the virtual camera.
                preview = output.copy()
                if settings.debug and not privacy_locked and effect.state.value == "VISIBLE":
                    overlay = frame.copy()
                    draw_debug(overlay, observation)
                    if settings.mirror:
                        overlay = cv2.flip(overlay, 1)
                    # Hide the entire raw inset during effects: OBS users may
                    # capture this preview instead of the dedicated clean window.
                    ph, pw = max(1, h // 3), max(1, w // 3)
                    preview[:ph, :pw] = cv2.resize(overlay, (pw, ph))
                finished = time.monotonic()
                if previous_finish is not None:
                    measured = 1 / max(finished - previous_finish, 1e-6)
                    fps = measured if fps == 0 else 0.90 * fps + 0.10 * measured
                previous_finish = finished
                packet = Packet(
                    preview, output, fps, inference_ms, (finished - captured) * 1000,
                    effect.state.value, f"{status.label} • {observation.reason}",
                    status.progress, status.score, background.status, background.image is not None,
                    background.warning, virtual.active, virtual.frames_sent,
                    # Background replaces the array on capture and never edits it in place.
                    saved_background=background.image,
                    privacy_locked=privacy_locked,
                    scan_preview=self._scan.preview if self._scan is not None else None,
                    motion_progress=self._recorder.progress if self._recorder is not None else None,
                    motion_active=background.motion is not None,
                    away_remaining=away.remaining,
                    away_locked=away_locked,
                )
                with self._lock:
                    self._packet = packet
                index += 1
                self._stop.wait(max(0, 1 / settings.fps - (time.monotonic() - processing_started)))
        except Exception as exc:
            log.exception("Pipeline stopped")
            self.error.emit(str(exc))
        finally:
            self._scan = None
            self._recorder = None
            for resource in (virtual, camera, tracker, segmenter):
                if resource is not None:
                    try:
                        resource.stop() if resource is virtual else resource.close()
                    except Exception as exc:
                        log.exception("Resource cleanup failed")
                        self.error.emit(str(exc))
            self.virtual_status.emit(False, "Camera ảo đã dừng")
