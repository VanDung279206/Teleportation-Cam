from collections import Counter
from dataclasses import asdict, replace
from pathlib import Path
import sys

from PySide6.QtCore import Qt, QSettings, QTimer, Signal, QLocale, QSignalBlocker, QStandardPaths, QRect
from PySide6.QtGui import QColor, QImage, QPainter, QShortcut, QKeySequence, QIcon, QAction, QFont
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox,
    QFormLayout, QFrame, QHBoxLayout, QLabel, QMainWindow,
    QMessageBox, QProgressBar, QPushButton, QScrollArea, QSlider,
    QSpinBox, QVBoxLayout, QWidget, QTabWidget, QFileDialog, QSystemTrayIcon, QMenu, QToolTip, QRubberBand,
)

from animecam.config import AWAY_LOCK_DELAYS, Settings, resource_root
from animecam import APP_NAME, APP_ID, __version__
from animecam.background_file import camera_background_path, read_background, write_background
from animecam.pipeline import Pipeline
from animecam.motion_ui import MotionDialog
from animecam.sound import SoundPlayer
from animecam.desktop import startup_enabled, set_startup, validated_request
from animecam.hotkeys import EFFECT_KEYS, PRESETS, EffectHotkeys
from animecam.shared_camera import list_cameras, mac_camera_permission, request_mac_camera_permission
from animecam.windows_output import WindowsCameraOutput, supported as windows_camera_supported


FONT_FAMILY = "Calibri"

STYLE = """
QWidget { font-family: 'Calibri'; font-size: 15px; color: #242424; }
QMainWindow, QDialog { background: #f3f3f3; }
QLabel { background: transparent; }
QLabel#brand { font-size: 18px; font-weight: 600; }
QLabel#muted { color: #666666; }
QLabel#section { font-weight: 600; }
QLabel#badge { color: #444444; }
QFrame#panel { background: transparent; border: none; }
QPushButton { background: #fafafa; border: 1px solid #c8c8c8; border-radius: 3px; padding: 7px 13px; }
QPushButton:hover { background: #ffffff; border-color: #8a8a8a; }
QPushButton:pressed { background: #e7e7e7; }
QPushButton:focus { border-color: #2667a9; }
QPushButton:disabled { color: #939393; background: #efefef; border-color: #dadada; }
QPushButton#primary { color: #ffffff; background: #285f96; border-color: #285f96; }
QPushButton#primary:hover { background: #3472ad; }
QPushButton#primary:disabled { color: #8c8c8c; background: #e7e7e7; border-color: #d4d4d4; }
QPushButton#quiet { background: transparent; border-color: transparent; padding: 5px 8px; }
QPushButton#quiet:hover { background: #e6e6e6; border-color: #d2d2d2; }
QComboBox, QSpinBox, QDoubleSpinBox { background: #ffffff; border: 1px solid #c5c5c5; border-radius: 2px; padding: 5px; min-height: 23px; }
QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled { background: #ededed; color: #8b8b8b; }
QComboBox QAbstractItemView { background: #ffffff; color: #242424; selection-background-color: #dbe9f5; selection-color: #242424; }
QComboBox::drop-down { border: none; width: 25px; }
QComboBox::down-arrow { image: url("__ASSETS__/down.svg"); width: 10px; height: 6px; }
QSpinBox, QDoubleSpinBox { padding-right: 24px; }
QSpinBox::up-button, QDoubleSpinBox::up-button { subcontrol-origin: border; subcontrol-position: top right; width: 22px; background: #f5f5f5; border: 1px solid #d0d0d0; border-bottom: none; }
QSpinBox::down-button, QDoubleSpinBox::down-button { subcontrol-origin: border; subcontrol-position: bottom right; width: 22px; background: #f5f5f5; border: 1px solid #d0d0d0; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: url("__ASSETS__/up.svg"); width: 8px; height: 5px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: url("__ASSETS__/down.svg"); width: 8px; height: 5px; }
QCheckBox { spacing: 8px; background: transparent; min-height: 24px; }
QCheckBox::indicator { width: 14px; height: 14px; background: #ffffff; border: 1px solid #8b8b8b; border-radius: 2px; }
QCheckBox::indicator:checked { background: #285f96; border-color: #285f96; image: url("__ASSETS__/check.svg"); }
QCheckBox::indicator:hover { border-color: #285f96; }
QProgressBar { background: #dddddd; border: none; max-height: 3px; }
QProgressBar::chunk { background: #285f96; }
QSlider::groove:horizontal { height: 3px; background: #d2d2d2; }
QSlider::sub-page:horizontal { background: #285f96; }
QSlider::handle:horizontal { width: 12px; margin: -5px 0; background: #ffffff; border: 1px solid #7d7d7d; border-radius: 2px; }
QScrollArea { border: none; background: #ffffff; }
QWidget#settingsPage { background: #ffffff; }
QTabWidget::pane { border: 1px solid #d0d0d0; background: #ffffff; top: -1px; }
QTabBar::tab { background: #e9e9e9; border: 1px solid #d0d0d0; border-bottom: none; padding: 8px 12px; margin-right: 2px; }
QTabBar::tab:selected { background: #ffffff; }
QTabBar::tab:hover:!selected { background: #f8f8f8; }
QScrollBar:vertical { background: #f4f4f4; width: 9px; }
QScrollBar::handle:vertical { background: #b8b8b8; min-height: 25px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QMenu { background: #ffffff; border: 1px solid #cccccc; padding: 4px; }
QMenu::item { padding: 6px 22px; }
QMenu::item:selected { background: #e3edf6; }
QToolTip { background: #ffffff; color: #242424; border: 1px solid #bbbbbb; padding: 4px; }
"""


def label(text, kind=None, wrap=False):
    widget = QLabel(text)
    if kind:
        widget.setObjectName(kind)
    widget.setWordWrap(wrap)
    return widget


def button(text, slot, kind=None):
    widget = QPushButton(text)
    if kind:
        widget.setObjectName(kind)
    widget.clicked.connect(slot)
    return widget


def card(title, caption=None):
    frame = QFrame()
    frame.setObjectName("panel")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(12)
    layout.addWidget(label(title, "section"))
    if caption:
        layout.addWidget(label(caption, "muted", True))
    return frame, layout


class VideoView(QWidget):
    def __init__(self, parent=None, empty_message="Bật camera để xem trước"):
        super().__init__(parent)
        self.image = QImage()
        self.empty_message = empty_message
        self.setMinimumSize(256, 144)

    def set_frame(self, bgr, mirror=False):
        h, w = bgr.shape[:2]
        # QImage must own its memory beyond the lifetime of a worker packet.
        self.image = QImage(bgr.data, w, h, bgr.strides[0], QImage.Format.Format_BGR888).copy()
        if mirror:
            self.image = self.image.mirrored(True, False)
        self.update()

    def clear(self):
        self.image = QImage()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#202020"))
        if not self.image.isNull():
            scaled = self.image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
            x, y = (self.width() - scaled.width()) // 2, (self.height() - scaled.height()) // 2
            painter.drawImage(self.rect().adjusted(x, y, -x, -y), self.image)
            return
        painter.setPen(QColor("#b0b0b0"))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.empty_message)


class OutputWindow(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Hình xuất sạch")
        self.resize(960, 540)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.video = VideoView()
        layout.addWidget(self.video)


class ScanView(VideoView):
    selected = Signal(object)

    def __init__(self):
        super().__init__(empty_message="Đang chuẩn bị…")
        self.band = QRubberBand(QRubberBand.Shape.Rectangle, self)
        self.origin = None
        self.mirror = self.editable = False

    def set_editable(self, enabled):
        self.editable = enabled
        self.setCursor(Qt.CursorShape.CrossCursor if enabled else Qt.CursorShape.ArrowCursor)
        self.origin = None
        self.band.hide()

    def _image_rect(self):
        size = self.image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        x, y = (self.width() - size.width()) // 2, (self.height() - size.height()) // 2
        return self.rect().adjusted(x, y, -x, -y)

    def mousePressEvent(self, event):
        point = event.position().toPoint()
        if self.editable and event.button() == Qt.MouseButton.LeftButton and self._image_rect().contains(point):
            self.origin = point
            self.band.setGeometry(QRect(self.origin, self.origin))
            self.band.show()

    def mouseMoveEvent(self, event):
        if self.origin is not None:
            area = QRect(self.origin, event.position().toPoint()).normalized()
            self.band.setGeometry(area.intersected(self._image_rect()))

    def mouseReleaseEvent(self, event):
        if self.origin is None:
            return
        rect = self._image_rect()
        area = QRect(self.origin, event.position().toPoint()).normalized().intersected(rect)
        self.origin = None
        self.band.hide()
        if min(area.width(), area.height()) < 5:
            return
        x = (area.x() - rect.x()) / rect.width()
        y = (area.y() - rect.y()) / rect.height()
        right = (area.right() + 1 - rect.x()) / rect.width()
        bottom = (area.bottom() + 1 - rect.y()) / rect.height()
        if self.mirror:
            x, right = 1 - right, 1 - x
        self.selected.emit((x, y, right, bottom))


class ScanDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Quét nền tại chỗ")
        self.resize(760, 550)
        self.session = None
        self.preview = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        header = QHBoxLayout()
        self.hint = label("", "section", True)
        self.percent = label("", "section")
        header.addWidget(self.hint, 1)
        header.addWidget(self.percent)
        layout.addLayout(header)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress)
        self.view = ScanView()
        self.view.selected.connect(self._rescan)
        layout.addWidget(self.view, 1)
        self.output_hint = label("", "muted", True)
        layout.addWidget(self.output_hint)
        actions = QHBoxLayout()
        self.retry = button("Quét lại", self.begin)
        self.fill = button("Vá vùng thiếu", self._fill)
        self.fill.setToolTip("Ước lượng vùng còn thiếu từ các điểm ảnh xung quanh.")
        self.apply_button = button("Dùng nền này", self._apply, "primary")
        for control in (self.retry, self.fill, self.apply_button):
            control.setAutoDefault(False)
        actions.addWidget(self.retry)
        actions.addWidget(self.fill)
        actions.addStretch()
        actions.addWidget(button("Hủy", self.reject))
        actions.addWidget(self.apply_button)
        layout.addLayout(actions)
        self.finished.connect(self._discard)
        shortcut = QShortcut(QKeySequence("F10"), self)
        shortcut.activated.connect(lambda: parent._command("hide"))

    def begin(self):
        worker = self.parent().worker
        if worker is None:
            return
        self.session = object()
        self.preview = None
        self.hint.setText("Giữ webcam cố định, nghiêng người sang một bên.")
        self.percent.setText("0%")
        self.progress.setValue(0)
        self.output_hint.setText("Bản quét chỉ hiển thị trong cửa sổ này.")
        self.view.clear()
        self.view.set_editable(False)
        self.fill.hide()
        self.apply_button.setEnabled(False)
        worker.command("scan_start", self.session)
        self.show()
        self.raise_()
        self.activateWindow()

    def display(self, packet):
        preview = packet.scan_preview
        if preview is None or preview.session is not self.session:
            return
        if packet.privacy_locked:
            self.output_hint.setText("Đã khóa ẩn. Bản quét đang được xem trước.")
        elif packet.state == "VISIBLE":
            self.output_hint.setText("Camera đang hiện hình trực tiếp. Bấm F10 để khóa ẩn.")
        else:
            self.output_hint.setText("Bản quét chỉ hiển thị trong cửa sổ này.")
        mirror = self.parent().settings.mirror
        if self.preview is preview and mirror == self.view.mirror:
            return
        self.preview = preview
        self.view.mirror = mirror
        self.view.set_frame(preview.image, mirror=mirror)
        self.view.set_editable(preview.ready)
        percent = int(100 * preview.coverage)
        self.percent.setText(f"{percent}% đã quét" if preview.filled else f"{percent}%")
        self.progress.setValue(percent)
        self.hint.setText(preview.hint)
        self.fill.setVisible(preview.can_fill)
        self.apply_button.setEnabled(preview.ready)

    def _fill(self):
        if self.session is not None and self.parent().worker is not None:
            self.parent().worker.command("scan_fill", self.session)

    def _rescan(self, bounds):
        if self.preview is not None and self.parent().worker is not None:
            self.view.set_editable(False)
            self.apply_button.setEnabled(False)
            self.parent().worker.command("scan_region", (self.preview, bounds))

    def _apply(self):
        if self.preview is not None and self.preview.ready and self.parent().worker is not None:
            self.parent().worker.command("scan_use", self.preview)
            self.apply_button.setEnabled(False)

    def complete(self, session, message):
        if session is self.session:
            self.session = None
            self.close()
            self.parent().status.setText(message)

    def _discard(self):
        if self.session is not None and self.parent().worker is not None:
            self.parent().worker.command("scan_cancel", self.session)
        self.session = self.preview = None
        self.view.clear()


def user_preferences():
    current = QSettings(APP_ID, APP_ID)
    if not current.allKeys():
        # Keep existing privacy settings, including start-hidden, on first upgrade.
        legacy = QSettings("AnimeCamFX", "AnimeCamFX")
        for key in legacy.allKeys():
            current.setValue(key, legacy.value(key))
    return current


def background_directory():
    root = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation)
    if not root:
        return None
    current = Path(root) / APP_ID / APP_NAME / "backgrounds"
    legacy = Path(root) / "AnimeCamFX" / "AnimeCamFX" / "backgrounds"
    # Reuse saved backgrounds in place. Never duplicate a private image on upgrade.
    return legacy if legacy.is_dir() and not current.exists() else current


class MainWindow(QMainWindow):
    audio_error = Signal(str)

    def __init__(self, persist=True, desktop_mode=False):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.resize(1180, 740)
        self.setMinimumSize(1000, 680)
        self.preferences = user_preferences() if persist else None
        self._background_dir = background_directory() if persist else None
        self.settings = self._load()
        self.worker = None
        self._closing = False
        self._quitting = False
        self._desktop_mode = desktop_mode
        self.tray = None
        self.tray_lock = QAction("Khóa ẩn ngay", self)
        self.tray_lock.triggered.connect(lambda: self._command("hide"))
        self._tray_hint_shown = False
        self._virtual_requested = False
        self.windows_output = WindowsCameraOutput()
        self._auto_camera = False
        self._last_demand = False
        self._retry_on_release = False
        self._camera_names = {}
        self._mac_pending_output = False
        self.sound = SoundPlayer(on_error=self.audio_error.emit)
        self.audio_error.connect(self._error)
        self.output_window = OutputWindow(self)
        self.scan_window = ScanDialog(self)
        self.motion_window = MotionDialog(self, VideoView())
        self.motion_active = False
        self.saved_background = None
        self._pending_background = None
        self._background_input_ready = False
        self.background_window = QDialog(self)
        self.background_window.setWindowTitle("Ảnh nền")
        self.background_window.resize(660, 430)
        self.background_window.finished.connect(self._discard_background_preview)
        background_layout = QVBoxLayout(self.background_window)
        self.background_view = VideoView(empty_message="Chưa có ảnh nền")
        background_layout.addWidget(self.background_view, 1)
        self.background_feedback = label("", "muted", True)
        background_layout.addWidget(self.background_feedback)
        remembered = QHBoxLayout()
        self.remembered_label = label("", "muted", True)
        remembered.addWidget(self.remembered_label, 1)
        self.recall_button = button("Xem lại", self._recall_background)
        self.recall_button.setToolTip("Xem nền đã nhớ trước khi dùng lại.")
        self.remember_button = button("Nhớ nền này", self._remember_background)
        self.remember_button.setToolTip("Lưu một bản trên máy để tự dùng khi bật lại webcam này.")
        self.forget_button = button("Quên nền", self._forget_background)
        self.forget_button.setToolTip("Xóa bản ứng dụng đã nhớ. Giữ nguyên nền đang dùng và tệp PNG đã xuất.")
        remembered.addWidget(self.recall_button)
        remembered.addWidget(self.remember_button)
        remembered.addWidget(self.forget_button)
        background_layout.addLayout(remembered)
        background_actions = QHBoxLayout()
        self.open_background_button = button("Mở PNG…", self._open_background_file)
        self.use_background_button = button("Dùng ảnh này", self._use_background_file)
        self.save_background_button = button("Lưu PNG…", self._save_background_file)
        for action in (self.open_background_button, self.use_background_button, self.save_background_button):
            background_actions.addWidget(action)
        background_actions.addStretch()
        background_actions.addWidget(button("Đóng", self.background_window.close))
        background_layout.addLayout(background_actions)
        self.hotkeys = EffectHotkeys(QApplication.instance(), self._command)
        self._build()
        self._setup_tray()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(16)
        self.output_timer = QTimer(self, interval=150)
        self.output_timer.timeout.connect(self._poll_windows_output)
        self.permission_timer = QTimer(self, interval=200)
        self.permission_timer.timeout.connect(self._poll_mac_permission)
        if desktop_mode and self.settings.virtual_on_launch and self._native_selected():
            QTimer.singleShot(0, self._arm_windows_output)
        for key, command in (*EFFECT_KEYS, ("Ctrl+B", "capture")):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setAutoRepeat(False)
            shortcut.activated.connect(lambda c=command: self._command(c))

    def _load(self):
        settings = Settings()
        if self.preferences:
            values = {}
            try:
                for name, default in asdict(settings).items():
                    values[name] = self.preferences.value(name, default, type=type(default))
                if values["away_lock_seconds"] not in AWAY_LOCK_DELAYS:
                    values["away_lock_seconds"] = 0
                settings = Settings(**values)
            except (TypeError, ValueError):
                pass
        return settings

    def _change(self, **changes):
        self.settings = replace(self.settings, **changes)
        if self.worker is not None:
            self.worker.configure(**changes)
        if self.preferences:
            for name, value in changes.items():
                self.preferences.setValue(name, value)

    def _build(self):
        container = QWidget()
        self.setCentralWidget(container)
        root = QVBoxLayout(container)
        root.setContentsMargins(18, 14, 18, 10)
        root.setSpacing(14)
        header = QHBoxLayout()
        self.camera_button = button("Bật camera", self._toggle_camera, "primary")
        header.addWidget(self.camera_button)
        self.virtual_button = button("Bật camera ảo", self._toggle_virtual)
        header.addWidget(self.virtual_button)
        header.addStretch()
        header.addWidget(button("Trợ giúp", self._help, "quiet"))
        header.addWidget(button("Thoát", self.request_quit, "quiet"))
        root.addLayout(header)
        body = QHBoxLayout()
        body.setSpacing(20)
        left = QVBoxLayout()
        left.setSpacing(12)
        preview_card, pv = card("Xem trước")
        pv.itemAt(0).widget().hide()
        preview_header = QHBoxLayout()
        self.live_label = label("Camera đang tắt", "muted")
        self.live_label.hide()
        self.metrics = label("", "muted")
        preview_header.addWidget(label("Xem trước", "section"))
        preview_header.addStretch()
        preview_header.addWidget(self.metrics)
        pv.addLayout(preview_header)
        self.video = VideoView()
        pv.addWidget(self.video, 1)
        bottom = QHBoxLayout()
        self.state_label = label("Camera đang tắt", "muted")
        bottom.addWidget(self.state_label)
        bottom.addStretch()
        bottom.addWidget(button("Hình xuất", self.output_window.show, "quiet"))
        pv.addLayout(bottom)
        left.addWidget(preview_card, 1)
        gesture_card, gl = card("Điều khiển")
        row = QHBoxLayout()
        self.gesture_label = label("Đang chờ camera", "muted", True)
        row.addWidget(self.gesture_label, 1)
        self.score_label = label("0%", "muted")
        self.score_label.hide()
        row.addWidget(self.score_label)
        gl.addLayout(row)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        gl.addWidget(self.progress)
        controls = QHBoxLayout()
        self.teleport_button = button("Dịch chuyển (F9)", lambda: self._command("trigger"))
        self.restore_button = button("Hiện ngay (F8)", lambda: self._command("restore"))
        self.restore_button.setToolTip("Hiện lại ngay, bỏ qua hiệu ứng và âm thanh")
        self.hide_button = button("Ẩn ngay (F10)", lambda: self._command("hide"))
        self.hide_button.setToolTip("Khóa ẩn kể cả khi chưa có nền. Cử chỉ sẽ tạm dừng.")
        controls.addWidget(self.teleport_button)
        controls.addWidget(self.hide_button)
        controls.addWidget(self.restore_button)
        gl.addLayout(controls)
        self.gesture_hint = label("Hai ngón tay lên trán, giữ 0,5 giây để dịch chuyển.", "muted", True)
        gl.addWidget(self.gesture_hint)
        left.addWidget(gesture_card)
        self.warning = label("", "muted", True)
        self.warning.setStyleSheet("color: #a13d21;")
        left.addWidget(self.warning)
        body.addLayout(left, 1)
        self.tabs = QTabWidget()
        self.tabs.setFixedWidth(360)
        self.tabs.setUsesScrollButtons(False)

        def add_tab(caption, frame):
            page = QWidget()
            page.setObjectName("settingsPage")
            layout = QVBoxLayout(page)
            layout.setContentsMargins(16, 18, 16, 18)
            # The selected tab already names the section.
            frame.layout().itemAt(0).widget().hide()
            layout.addWidget(frame)
            layout.addStretch()
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            self.tabs.addTab(scroll, caption)
        camera_card, cl = card("Camera")
        form = QFormLayout()
        form.setSpacing(10)
        self.camera_combo = QComboBox()
        self.camera_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.camera_combo.setMinimumContentsLength(8)
        self.camera_combo.currentIndexChanged.connect(self._camera_selected)
        device_row = QHBoxLayout()
        device_row.addWidget(self.camera_combo, 1)
        self.refresh_cameras = button("Làm mới", self._refresh_camera_devices)
        self.refresh_cameras.setToolTip("Cập nhật danh sách webcam")
        device_row.addWidget(self.refresh_cameras)
        form.addRow("Thiết bị", device_row)
        self.camera_mode = QComboBox()
        if sys.platform == "darwin":
            self.camera_mode.addItem("AVFoundation", "shared")
        else:
            self.camera_mode.addItem("Dùng chung (Windows)", "shared")
            self.camera_mode.addItem("Tương thích", "compatibility")
        self.camera_mode.setCurrentIndex(max(0, self.camera_mode.findData(self.settings.camera_mode)))
        self.camera_mode.setToolTip("Dùng chung: giữ camera cho các ứng dụng khác, theo định dạng Windows đang dùng.\nTương thích: có thể chiếm riêng webcam; bấm Tắt camera khi dùng ở ứng dụng khác.")
        self.camera_mode.currentIndexChanged.connect(lambda i: self._camera_mode_changed())
        if sys.platform == "darwin":
            self.camera_mode.hide()
        else:
            form.addRow("Chế độ", self.camera_mode)
        self.resolution = QComboBox()
        for w, h in ((640, 480), (1280, 720), (1920, 1080)):
            self.resolution.addItem(f"{w} × {h}", (w, h))
        idx = next((i for i in range(self.resolution.count())
                    if tuple(self.resolution.itemData(i)) == (self.settings.width, self.settings.height)), 1)
        self.resolution.setCurrentIndex(max(0, idx))
        self.resolution.currentIndexChanged.connect(self._resolution_changed)
        if sys.platform == "darwin":
            self.resolution.hide()
        else:
            form.addRow("Độ phân giải", self.resolution)
        self.fps_spin = QSpinBox()
        self.fps_spin.setRange(5, 60)
        self.fps_spin.setValue(self.settings.fps)
        self.fps_spin.valueChanged.connect(lambda v: self._change(fps=v))
        if sys.platform == "darwin":
            self.fps_spin.hide()
        else:
            form.addRow("FPS", self.fps_spin)
        cl.addLayout(form)
        self.mirror = QCheckBox("Lật gương")
        self.mirror.setToolTip("Áp dụng cho cả xem trước và hình xuất")
        self.mirror.setChecked(self.settings.mirror)
        self.mirror.toggled.connect(lambda v: self._change(mirror=v))
        cl.addWidget(self.mirror)
        cl.addSpacing(6)
        cl.addWidget(label("Nền trống", "section"))
        self.scan_button = button("Quét nền tại chỗ…", self._open_scan)
        self.scan_button.setToolTip("Nghiêng sang hai bên để ghép nền khi vẫn ngồi trước webcam.")
        self.scan_button.setEnabled(False)
        self.motion_button = button("Nền động…", self._open_motion)
        self.motion_button.setEnabled(False)
        self.motion_button.setToolTip("Ghi 5 giây phòng trống để phát lặp khi ẩn.")
        modes = QHBoxLayout()
        modes.addWidget(self.scan_button, 1)
        modes.addWidget(self.motion_button, 1)
        cl.addLayout(modes)
        self.capture_button = button("Chụp nền trống", lambda: self._command("capture"))
        cl.addWidget(self.capture_button)
        self.auto_background = QCheckBox("Tự chụp khi không có người")
        self.auto_background.setChecked(self.settings.auto_background)
        self.auto_background.toggled.connect(self._auto_background_changed)
        cl.addWidget(self.auto_background)
        self.adapt_background_light = QCheckBox("Nền thích nghi ánh sáng")
        self.adapt_background_light.setChecked(self.settings.adapt_background_light)
        self.adapt_background_light.setToolTip("Chỉnh nhẹ độ sáng ảnh nền khi đang ẩn.")
        self.adapt_background_light.toggled.connect(lambda enabled: self._change(adapt_background_light=enabled))
        cl.addWidget(self.adapt_background_light)
        self.auto_capture_button = button("Chờ chụp nền mới", lambda: self._command("auto_capture"))
        cl.addWidget(self.auto_capture_button)
        self.background_label = label("", "muted", True)
        background_row = QHBoxLayout()
        background_row.addWidget(self.background_label, 1)
        self.view_background_button = button("Ảnh nền…", self._show_background)
        self._camera_mode_changed()
        background_row.addWidget(self.view_background_button)
        cl.addLayout(background_row)
        add_tab("Camera", camera_card)
        effect_card, el = card("Hiệu ứng")
        self.enabled = QCheckBox("Bật dịch chuyển")
        self.enabled.setChecked(self.settings.enabled)
        self.enabled.toggled.connect(lambda v: self._change(enabled=v))
        el.addWidget(self.enabled)
        self.quick_disappear = QCheckBox("Biến mất tức thì")
        self.quick_disappear.setChecked(self.settings.quick_disappear)
        self.quick_disappear.toggled.connect(self._quick_changed)
        el.addWidget(self.quick_disappear)
        self.complete_hide = QCheckBox("Ẩn hoàn toàn")
        self.complete_hide.setToolTip("Chỉ hiện ảnh nền đã chụp. Bỏ chọn có thể còn viền người.")
        self.complete_hide.setChecked(self.settings.complete_hide)
        self.complete_hide.toggled.connect(lambda v: self._change(complete_hide=v))
        el.addWidget(self.complete_hide)
        el.addWidget(label("Nền động luôn ẩn hoàn toàn.", "muted", True))
        ef = QFormLayout()
        self.glow_slider = QSlider(Qt.Orientation.Horizontal)
        self.glow_slider.setRange(0, 150)
        self.glow_slider.setValue(round(self.settings.glow * 100))
        self.glow_slider.setToolTip("Cường độ vệt sáng: 0–150%")
        self.glow_slider.valueChanged.connect(lambda v: self._change(glow=v / 100))
        ef.addRow("Độ sáng", self.glow_slider)
        self.disappear = self._duration(self.settings.disappear_seconds, 0.3, 0.7, "disappear_seconds")
        self.appear = self._duration(self.settings.appear_seconds, 0.2, 1.5, "appear_seconds")
        ef.addRow("Biến mất", self.disappear)
        ef.addRow("Xuất hiện lại", self.appear)
        self.sensitivity = QSlider(Qt.Orientation.Horizontal)
        self.sensitivity.setRange(0, 100)
        self.sensitivity.setValue(round(self.settings.sensitivity * 100))
        self.sensitivity.setToolTip("Tăng độ nhạy để mở rộng vùng nhận cử chỉ trên trán")
        self.sensitivity.valueChanged.connect(lambda v: self._change(sensitivity=v / 100))
        ef.addRow("Độ nhạy", self.sensitivity)
        self.quality = QComboBox()
        for caption, interval in (("Mượt", 1), ("Cân bằng", 2), ("Tiết kiệm CPU", 3)):
            self.quality.addItem(caption, interval)
        self.quality.setCurrentIndex(self.settings.segmentation_every - 1)
        self.quality.currentIndexChanged.connect(lambda i: self._change(segmentation_every=i + 1))
        ef.addRow("Chất lượng", self.quality)
        el.addLayout(ef)
        self.debug = QCheckBox("Xem điểm nhận diện")
        self.debug.setChecked(self.settings.debug)
        self.debug.toggled.connect(lambda v: self._change(debug=v))
        el.addWidget(self.debug)
        self.disappear.setEnabled(not self.settings.quick_disappear)
        add_tab("Hiệu ứng", effect_card)
        audio_card, al = card("Âm thanh khi xuất hiện")
        self.sound_file_label = label(self._sound_caption(), "muted", True)
        al.addWidget(self.sound_file_label)
        sound_buttons = QHBoxLayout()
        sound_buttons.addWidget(button("Chọn tệp…", self._select_sound))
        sound_buttons.addWidget(button("Mặc định", self._default_sound))
        al.addLayout(sound_buttons)
        self.sound_enabled = QCheckBox("Bật âm thanh")
        self.sound_enabled.setChecked(self.settings.sound_enabled)
        self.sound_enabled.toggled.connect(lambda v: self._change(sound_enabled=v))
        al.addWidget(self.sound_enabled)
        audio_form = QFormLayout()
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(round(self.settings.sound_volume * 100))
        self.volume.valueChanged.connect(lambda v: self._change(sound_volume=v / 100))
        audio_form.addRow("Âm lượng", self.volume)
        self.audio_output = QComboBox()
        self.audio_output.addItem("Mặc định hệ thống", -1)
        self.audio_output.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.audio_output.setMinimumContentsLength(14)
        try:
            for device_id, name in self.sound.outputs():
                self.audio_output.addItem(name, device_id)
        except Exception:
            self.audio_output.setToolTip("Chưa đọc được danh sách thiết bị âm thanh. Bạn vẫn có thể thử thiết bị mặc định.")
        device_index = self.audio_output.findData(self.settings.audio_device)
        if device_index < 0:
            self._change(audio_device=-1)
        self.audio_output.setCurrentIndex(max(0, device_index))
        self.audio_output.currentIndexChanged.connect(lambda i: self._change(audio_device=self.audio_output.itemData(i)))
        audio_form.addRow("Thiết bị phát", self.audio_output)
        al.addLayout(audio_form)
        al.addWidget(button("Nghe thử", lambda: self._play_sound(preview=True)))
        al.addWidget(label("Âm thanh phát trên máy. Chia sẻ âm thanh máy nếu muốn người trong cuộc gọi nghe.", "muted", True))
        add_tab("Âm thanh", audio_card)
        vl = QHBoxLayout()
        self.virtual_label = label("Camera ảo đang tắt", "muted", True)
        vl.addWidget(self.virtual_label)
        desktop_card, dl = card("Cài đặt")
        dl.setSpacing(10)
        dl.addWidget(label("Camera ảo", "section"))
        self.output_backend = QComboBox()
        if windows_camera_supported():
            self.output_backend.addItem("Teleportation Cam", "windows")
        self.output_backend.addItem("OBS Virtual Camera", "obs")
        self.output_backend.setCurrentIndex(max(0, self.output_backend.findData(self.settings.virtual_backend)))
        self.output_backend.currentIndexChanged.connect(self._output_backend_changed)
        dl.addWidget(self.output_backend)
        self.output_on_launch = QCheckBox("Sẵn sàng khi mở ứng dụng")
        self.output_on_launch.setChecked(self.settings.virtual_on_launch)
        self.output_on_launch.toggled.connect(lambda enabled: self._change(virtual_on_launch=enabled))
        dl.addWidget(self.output_on_launch)
        dl.addWidget(label("Quyền riêng tư", "section"))
        self.start_hidden = QCheckBox("Ẩn ngay khi bật camera")
        self.start_hidden.setChecked(self.settings.start_hidden)
        self.start_hidden.setToolTip("Áp dụng từ lần bật camera tiếp theo. Bấm F8 để hiện ngay.")
        self.start_hidden.toggled.connect(lambda enabled: self._change(start_hidden=enabled))
        dl.addWidget(self.start_hidden)
        away_row = QHBoxLayout()
        away_row.addWidget(label("Tự khóa khi vắng người"))
        away_row.addStretch()
        self.away_lock = QComboBox()
        for delay in AWAY_LOCK_DELAYS:
            self.away_lock.addItem(f"{delay} giây" if delay else "Tắt", delay)
        self.away_lock.setCurrentIndex(self.away_lock.findData(self.settings.away_lock_seconds))
        self.away_lock.setToolTip("Khóa ẩn khi khung hình trống liên tục. Bấm F8 để hiện lại.")
        self.away_lock.currentIndexChanged.connect(
            lambda: self._change(away_lock_seconds=self.away_lock.currentData())
        )
        away_row.addWidget(self.away_lock)
        dl.addLayout(away_row)
        dl.addWidget(label("Ứng dụng", "section"))
        self.startup = QCheckBox("Khởi động cùng Windows")
        self.startup.setToolTip("Chạy ở khay hệ thống, không tự bật camera")
        self.startup.setChecked(startup_enabled())
        self.startup.toggled.connect(self._startup_changed)
        if sys.platform == "win32":
            dl.addWidget(self.startup)
        else:
            self.startup.hide()
        self.close_to_tray = QCheckBox("Thu xuống khay khi đóng cửa sổ")
        self.close_to_tray.setChecked(self.settings.close_to_tray)
        self.close_to_tray.toggled.connect(lambda v: self._change(close_to_tray=v))
        dl.addWidget(self.close_to_tray)
        dl.addWidget(label("Camera vẫn chạy khi thu xuống khay.", "muted", True))
        if self.hotkeys.supported:
            dl.addWidget(label("Phím tắt ngoài ứng dụng", "section"))
        self.hotkey_combo = QComboBox()
        self.hotkey_combo.addItem("Tắt", "")
        for preset in PRESETS:
            self.hotkey_combo.addItem(f"{preset} + F8, F9, F10", preset)
        self.hotkey_combo.setCurrentIndex(max(0, self.hotkey_combo.findData(self.settings.hotkey_preset)))
        self.hotkey_combo.setEnabled(self.hotkeys.supported)
        self.hotkey_combo.currentIndexChanged.connect(self._hotkey_preset_changed)
        self.hotkey_status = label("", "muted", True)
        if self.hotkeys.supported:
            dl.addWidget(self.hotkey_combo)
            dl.addWidget(self.hotkey_status)
        else:
            self.hotkey_combo.hide()
            self.hotkey_status.hide()
        dl.addWidget(label(f"Phiên bản {__version__}", "muted"))
        add_tab("Cài đặt", desktop_card)
        body.addWidget(self.tabs)
        root.addLayout(body, 1)
        self.status = label("Sẵn sàng", "muted", True)
        footer = QHBoxLayout()
        footer.addWidget(self.status, 1)
        footer.addLayout(vl)
        root.addLayout(footer)
        self._set_running(False)

    def _duration(self, value, low, high, key):
        spin = QDoubleSpinBox()
        spin.setRange(low, high)
        spin.setSingleStep(0.05)
        spin.setDecimals(2)
        spin.setSuffix(" giây")
        spin.setValue(value)
        spin.valueChanged.connect(lambda v: self._change(**{key: v}))
        return spin

    def _quick_changed(self, enabled):
        self._change(quick_disappear=enabled)
        self.disappear.setEnabled(not enabled)

    def _play_sound(self, preview=False):
        if self._closing or (not preview and (not self.settings.sound_enabled or self.worker is None)):
            return
        self.sound.play(self.settings.sound_volume, self.settings.audio_device, self.settings.sound_file)

    def _sound_caption(self):
        return (Path(self.settings.sound_file).name if self.settings.sound_file
                else "Goku Instant Transmission · 0,89 giây")

    def _select_sound(self):
        path, _ = QFileDialog.getOpenFileName(self, "Chọn âm thanh dịch chuyển", "",
                                             "Âm thanh (*.mp3 *.wav *.ogg *.flac)",
                                             options=QFileDialog.Option.DontUseNativeDialog)
        if path:
            self._change(sound_file=path)
            self.sound_file_label.setText(self._sound_caption())

    def _default_sound(self):
        self._change(sound_file="")
        self.sound_file_label.setText(self._sound_caption())

    def _auto_background_changed(self, enabled):
        self._change(auto_background=enabled)
        self.auto_capture_button.setEnabled(enabled and self.worker is not None)
        if self.worker is None:
            self._update_idle_background_hint()

    @property
    def has_tray(self):
        return self.tray is not None and self.tray.isVisible()

    def _setup_tray(self):
        if not self._desktop_mode or not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(QIcon(str(resource_root() / "assets" / "teleportationcam.ico")), self)
        menu = QMenu(self)
        menu.addAction(f"Mở {APP_NAME}", self.show_window)
        menu.addAction(self.tray_lock)
        menu.addSeparator()
        for title, callback in (
            ("Bật camera và camera ảo", self.start_output),
            ("Dừng camera", self._stop_camera),
            ("Thoát ứng dụng", self.request_quit),
        ):
            action = QAction(title, menu)
            action.triggered.connect(callback)
            menu.addAction(action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self.show_window() if reason in (
            QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick) else None)
        self.tray.setToolTip(f"{APP_NAME} • webcam đang tắt")
        self.tray.show()
        QApplication.instance().setQuitOnLastWindowClosed(False)

    def show_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _startup_changed(self, enabled):
        try:
            set_startup(enabled)
        except OSError as exc:
            with QSignalBlocker(self.startup):
                self.startup.setChecked(not enabled)
            self._error(f"Không đổi được tùy chọn khởi động cùng Windows: {exc}")

    def _stop_camera(self, *, restart_on_request=False):
        self._retry_on_release = restart_on_request
        if self.worker is not None:
            self.motion_window.close()
            self.motion_button.setEnabled(False)
            self.scan_window.close()
            self.scan_button.setEnabled(False)
            self._background_input_ready = False
            if self.background_window.isVisible():
                self._refresh_background_preview()
            self.windows_output.set_forwarding(False)
            self.hotkeys.clear()
            self.worker.stop()
            self.camera_button.setEnabled(False)

    def request_quit(self):
        self._quitting = True
        self.close()

    def apply_launch_request(self, payload):
        request = validated_request(payload)
        if self._closing:
            return
        if request["show"]:
            self.show_window()
        if request["virtual"]:
            self.start_output()
        elif request["camera"] and self.worker is None:
            self._toggle_camera()

    def start_output(self):
        if self._closing:
            return
        if self._native_selected():
            if self._arm_windows_output() and self.worker is None:
                self._toggle_camera()
            return
        if self.worker is None:
            self._start_camera(with_virtual=True)
            return
        self._start_obs_output()

    def _start_obs_output(self):
        if not self.virtual_button.property("active") and not self._virtual_requested:
            self._virtual_requested = True
            self._command("virtual_start")
        self.status.setText("Đang chuẩn bị camera…")

    def _resolution_changed(self, index):
        w, h = self.resolution.itemData(index)
        self._change(width=w, height=h)

    def _camera_mode_changed(self):
        self._change(camera_mode=self.camera_mode.currentData())
        self._refresh_camera_devices()
        can_configure = self.worker is None and self.settings.camera_mode == "compatibility"
        for widget in (self.resolution, self.fps_spin):
            widget.setEnabled(can_configure)
            widget.setToolTip("Chế độ dùng chung giữ độ phân giải và FPS do Windows chọn." if not can_configure else "")

    def _named_cameras(self):
        return sys.platform in ("win32", "darwin") and self.settings.camera_mode == "shared"

    def _refresh_camera_devices(self):
        named = self._named_cameras()
        self.refresh_cameras.setVisible(named)
        with QSignalBlocker(self.camera_combo):
            self.camera_combo.clear()
            if not named:
                for index in range(10):
                    self.camera_combo.addItem(f"Camera {index}", index)
                self.camera_combo.setCurrentIndex(max(0, min(self.settings.camera_index, 9)))
                self._sync_idle_background()
                return
            try:
                devices = list_cameras()
            except (OSError, RuntimeError, AttributeError):
                devices = []
                empty_label = "Chưa đọc được danh sách webcam"
            else:
                empty_label = "Chưa tìm thấy webcam"
            self._camera_names = {device.identifier: device.name for device in devices}
            counts = Counter(self._camera_names.values())
            for device in devices:
                text = f"{device.name} ({self.camera_combo.count() + 1})" if counts[device.name] > 1 else device.name
                self.camera_combo.addItem(text, device.identifier)
            saved = self.settings.camera_device_id
            index = next(
                (i for i, device in enumerate(devices) if device.identifier.casefold() == saved.casefold()), -1,
            ) if saved else self.settings.camera_index
            if saved and index < 0:
                name = self.settings.camera_device_name or "Webcam đã chọn"
                self.camera_combo.addItem(f"{name} (đã ngắt)", saved)
                index = self.camera_combo.count() - 1
            elif not 0 <= index < self.camera_combo.count():
                if not devices:
                    self.camera_combo.addItem(empty_label)
                else:
                    self.camera_combo.addItem("Hãy chọn webcam")
                index = self.camera_combo.count() - 1
            self.camera_combo.setCurrentIndex(index)
        self._camera_selected()

    def _camera_selected(self):
        self.camera_combo.setToolTip(self.camera_combo.currentText())
        device = self.camera_combo.currentData()
        if isinstance(device, int):
            self._change(camera_index=device)
        elif device in self._camera_names:
            name = self._camera_names[device]
            if (device, name) != (self.settings.camera_device_id, self.settings.camera_device_name):
                self._change(camera_device_id=device, camera_device_name=name)
        self._sync_idle_background()

    def _sync_idle_background(self):
        if self.worker is not None:
            return
        self.background_window.close()
        self._update_idle_background_hint()

    def _update_idle_background_hint(self):
        path = camera_background_path(self._background_dir, self.settings)
        remembered = self._has_remembered_background(path)
        self.view_background_button.setEnabled(remembered)
        if remembered:
            self.background_label.setText("Đã nhớ nền cho webcam này.")
        elif self.settings.auto_background:
            self.background_label.setText("Rời khung hình 2 giây, giữ camera cố định.")
        else:
            self.background_label.setText("Bấm chụp rồi rời khung hình trong 3 giây.")

    @staticmethod
    def _has_remembered_background(path):
        try:
            return path is not None and path.is_file()
        except OSError:
            return False

    def _set_running(self, running):
        self.camera_combo.setEnabled(not running)
        self.refresh_cameras.setEnabled(not running)
        self.camera_mode.setEnabled(not running and not self.windows_output.active)
        self.resolution.setEnabled(not running and self.settings.camera_mode == "compatibility")
        self.fps_spin.setEnabled(not running and self.settings.camera_mode == "compatibility")
        self.capture_button.setEnabled(running)
        self.auto_capture_button.setEnabled(running and self.settings.auto_background)
        self.teleport_button.setEnabled(running)
        self.restore_button.setEnabled(running)
        self.hide_button.setEnabled(running)
        self.tray_lock.setEnabled(running)
        self._sync_output_controls()
        self.camera_button.setText("Tắt camera" if running else "Bật camera")
        if not running:
            self.state_label.setText("Camera đang tắt")
            self.gesture_hint.show()
            self.teleport_button.setText("Dịch chuyển (F9)")
        if self.tray is not None:
            self.tray.setToolTip(f"{APP_NAME} • webcam đang {'chạy' if running else 'tắt'}")
        self._sync_hotkeys(running)

    def _hotkey_preset_changed(self):
        self._change(hotkey_preset=self.hotkey_combo.currentData())
        self._sync_hotkeys(self.worker is not None and self.camera_button.isEnabled() and not self._closing)

    def _sync_hotkeys(self, running):
        preset = self.hotkey_combo.currentData()
        self.hotkeys.clear()
        if not self.hotkeys.supported:
            message = "Tính năng chỉ có trên Windows."
        elif not preset:
            message = ""
        elif not running:
            message = "Phím tắt có hiệu lực khi bật camera."
        else:
            conflict = self.hotkeys.register(preset)
            message = (f"Không đăng ký được {conflict}. Hãy chọn tổ hợp khác." if conflict
                       else f"{preset}+F8 hiện ngay · F9 dịch chuyển · F10 ẩn ngay.")
            if conflict:
                self.status.setText(message)
        self.hotkey_status.setText(message)

    def _open_scan(self):
        if self.motion_window.isVisible():
            return
        if self.scan_window.isVisible():
            self.scan_window.raise_()
            self.scan_window.activateWindow()
        elif self._background_input_ready:
            self.background_window.close()
            self.scan_window.begin()

    def _open_motion(self):
        if self.motion_window.isVisible():
            self.motion_window.raise_()
            self.motion_window.activateWindow()
        elif self._background_input_ready and not self.scan_window.isVisible():
            self.background_window.close()
            self.motion_window.begin(self.motion_active)

    def _show_background(self):
        self._pending_background = None
        self.background_feedback.setText("Lưu hoặc nhớ nền chỉ giữ một ảnh tĩnh." if self.motion_active else "")
        self._refresh_background_preview()
        self.background_window.show()
        self.background_window.raise_()
        self.background_window.activateWindow()

    def _discard_background_preview(self):
        self._pending_background = None
        self.background_view.clear()

    def _refresh_background_preview(self):
        pending = self._pending_background
        preview = self.saved_background if pending is None else pending
        path = camera_background_path(self._background_dir, self.settings)
        remembered = self._has_remembered_background(path)
        if self.worker is None and remembered:
            try:
                preview = read_background(path)
            except (OSError, ValueError):
                self.background_feedback.setText("Không đọc được nền đã lưu.")
        self.remembered_label.setText("Nền đã nhớ" if remembered else "Tự dùng khi bật lại webcam")
        online = self.worker is not None
        self.recall_button.setVisible(remembered and online)
        self.recall_button.setEnabled(self._background_input_ready)
        self.remember_button.setVisible(path is not None and online)
        self.remember_button.setText("Thay nền đã nhớ" if remembered else "Nhớ nền này")
        self.remember_button.setEnabled(self._background_input_ready and pending is None and self.saved_background is not None)
        self.remembered_label.setVisible(path is not None)
        self.forget_button.setVisible(remembered)
        if preview is None:
            self.background_view.clear()
        else:
            self.background_view.set_frame(preview, mirror=self.settings.mirror)
        for action in (self.open_background_button, self.use_background_button, self.save_background_button):
            action.setVisible(online)
        self.open_background_button.setEnabled(self._background_input_ready)
        self.use_background_button.setEnabled(self._background_input_ready and pending is not None)
        self.save_background_button.setEnabled(pending is None and self.saved_background is not None)

    def _remember_background(self):
        path = camera_background_path(self._background_dir, self.settings)
        image = self.saved_background
        if path is None or image is None or self._pending_background is not None or not self._background_input_ready:
            return
        try:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            write_background(path, image)
        except (OSError, ValueError):
            self.background_feedback.setText("Không lưu được nền cho webcam này.")
            return
        self.background_feedback.setText("Lần sau webcam sẽ dùng ảnh này.")
        self._refresh_background_preview()

    def _forget_background(self):
        path = camera_background_path(self._background_dir, self.settings)
        if path is None:
            return
        try:
            path.unlink(missing_ok=True)
        except OSError:
            self.background_feedback.setText("Không xóa được nền đã lưu.")
            return
        if self.worker is None:
            self._sync_idle_background()
            self.status.setText("Đã quên nền của webcam này.")
        else:
            self._pending_background = None
            self.background_feedback.setText("Đã quên nền. Phiên này vẫn dùng ảnh hiện tại.")
            self._refresh_background_preview()

    def _open_background_file(self):
        path, _ = QFileDialog.getOpenFileName(self.background_window, "Mở ảnh nền", "", "Ảnh PNG (*.png)")
        if path and self._background_input_ready:
            self._preview_background_file(Path(path))

    def _recall_background(self):
        path = camera_background_path(self._background_dir, self.settings)
        if path is not None and self._background_input_ready:
            self._preview_background_file(path)

    def _preview_background_file(self, path):
        try:
            image = read_background(path)
        except (OSError, ValueError) as exc:
            self._pending_background = None
            self._refresh_background_preview()
            self.background_feedback.setText(str(exc) if isinstance(exc, ValueError) else "Không đọc được tệp đã chọn.")
            return
        self._pending_background = image
        h, w = image.shape[:2]
        self.background_feedback.setText(f"{w} × {h} · Kiểm tra ảnh rồi bấm Dùng ảnh này.")
        self._refresh_background_preview()

    def _use_background_file(self):
        if self.worker is None or not self._background_input_ready or self._pending_background is None:
            return
        if self.worker.command("use_background", self._pending_background):
            self._pending_background = None
            self.background_feedback.setText("Đang áp dụng ảnh nền…")
            self._refresh_background_preview()

    def _save_background_file(self):
        image = self.saved_background
        if image is None or self._pending_background is not None:
            return
        dialog = QFileDialog(self.background_window, "Lưu ảnh nền")
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setNameFilter("Ảnh PNG (*.png)")
        dialog.setDefaultSuffix("png")
        dialog.selectFile("nen-trong.png")
        if not dialog.exec():
            return
        try:
            write_background(Path(dialog.selectedFiles()[0]), image)
        except (OSError, ValueError) as exc:
            self.background_feedback.setText(str(exc) if isinstance(exc, ValueError) else "Không lưu được tệp vào thư mục đã chọn.")
        else:
            self.background_feedback.setText("Đã lưu ảnh nền PNG.")

    def _toggle_camera(self):
        if self.worker is not None:
            self._stop_camera()
            self.status.setText("Đang dừng và giải phóng camera…")
            return
        self._start_camera()

    def _allow_mac_camera(self, with_virtual):
        try:
            permission = mac_camera_permission()
            if permission == 0:
                self._mac_pending_output |= with_virtual
                if not self.permission_timer.isActive():
                    request_mac_camera_permission()
                    self.camera_button.setEnabled(False)
                    self.permission_timer.start()
                    self.status.setText("Đang chờ cấp quyền camera…")
                return False
        except (RuntimeError, OSError) as exc:
            self._error(str(exc))
            return False
        if permission < 0:
            self._error(f"Cho phép {APP_NAME} dùng camera trong Cài đặt hệ thống → Quyền riêng tư & Bảo mật.")
            return False
        return True

    def _poll_mac_permission(self):
        try:
            if mac_camera_permission() == 0:
                return
        except (RuntimeError, OSError) as exc:
            self.permission_timer.stop()
            self._mac_pending_output = False
            self.camera_button.setEnabled(True)
            self._error(str(exc))
            return
        self.permission_timer.stop()
        self.camera_button.setEnabled(True)
        with_virtual, self._mac_pending_output = self._mac_pending_output, False
        if not self._closing and self.worker is None:
            self._start_camera(with_virtual=with_virtual)

    def _start_camera(self, *, with_virtual=False):
        if sys.platform == "darwin" and not self._allow_mac_camera(with_virtual):
            return
        if self._named_cameras() and not self.camera_combo.currentData():
            self._refresh_camera_devices()
            if not self.camera_combo.currentData():
                self._error("Hãy kết nối webcam, bấm Làm mới rồi chọn thiết bị.")
                return
        self.background_window.close()
        self.view_background_button.setEnabled(False)
        self.windows_output.set_forwarding(True)
        self.worker = Pipeline(self.settings, self, frame_sink=self.windows_output.send,
                               background_dir=self._background_dir)
        self.worker.error.connect(self._error)
        self.worker.notice.connect(self.status.setText)
        self.worker.background_file_status.connect(self.background_feedback.setText)
        self.worker.scan_finished.connect(self.scan_window.complete)
        self.worker.motion_finished.connect(self.motion_window.complete)
        self.worker.virtual_status.connect(self._virtual_status)
        self.worker.return_sound.connect(self._play_sound)
        self.worker.finished.connect(self._finished)
        self._set_running(True)
        self.status.setText("Đang bật camera…")
        self.worker.start()
        if with_virtual:
            self._start_obs_output()

    def _command(self, command):
        if self.worker is not None:
            if command == "auto_capture":
                self.auto_background.setChecked(True)
            self.worker.command(command)

    def _toggle_virtual(self):
        if self._native_selected():
            if self.windows_output.active:
                self._disarm_windows_output()
            else:
                self._arm_windows_output()
            return
        active = self.virtual_button.property("active") or False
        self._virtual_requested = not active
        self._sync_output_controls()
        self.virtual_button.setEnabled(False)
        self._command("virtual_stop" if active else "virtual_start")

    def _virtual_status(self, active, message):
        self._virtual_requested = False
        self.virtual_button.setProperty("active", active)
        self._sync_output_controls()
        if not self._native_selected():
            self.virtual_label.setText(message)

    def _native_selected(self):
        return self.output_backend.currentData() == "windows"

    def _output_backend_changed(self):
        self._change(virtual_backend=self.output_backend.currentData())
        self.virtual_label.setText("Camera ảo đang tắt")
        self._sync_output_controls()

    def _sync_output_controls(self):
        native = self._native_selected()
        active = self.windows_output.active if native else bool(self.virtual_button.property("active"))
        self.output_backend.setEnabled(not active and not self._virtual_requested)
        self.output_on_launch.setEnabled(native)
        self.virtual_button.setToolTip(
            "Chọn Teleportation Cam trong cuộc gọi." if native
            else "Chọn OBS Virtual Camera trong cuộc gọi.")
        self.virtual_button.setText("Tắt camera ảo" if active else "Bật camera ảo")
        self.virtual_button.setEnabled(not self._closing and (native or self.worker is not None))

    def _arm_windows_output(self):
        if self._closing or not self._native_selected():
            return False
        if self.windows_output.active:
            return True
        if self.settings.camera_mode != "shared":
            self._error("Chọn Camera → Chế độ → Dùng chung để dùng Teleportation Cam.")
            return False
        try:
            self.windows_output.start()
        except RuntimeError as exc:
            self._error(str(exc))
            return False
        self.windows_output.set_forwarding(self.worker is not None and self.camera_button.isEnabled())
        self.camera_mode.setEnabled(False)
        self.virtual_label.setText("Chọn Teleportation Cam trong cuộc gọi")
        self._sync_output_controls()
        self.output_timer.start()
        return True

    def _disarm_windows_output(self):
        self.output_timer.stop()
        self.windows_output.close()
        self._last_demand = False
        if self._auto_camera:
            self._stop_camera()
        self._auto_camera = False
        self.camera_mode.setEnabled(self.worker is None and not self._closing)
        self.virtual_label.setText("Camera ảo đang tắt")
        self._sync_output_controls()

    def _poll_windows_output(self):
        try:
            demand = self.windows_output.demand()
        except RuntimeError as exc:
            self._disarm_windows_output()
            self._error(str(exc))
            return
        if demand == self._last_demand:
            return
        self._last_demand = demand
        if demand:
            self.virtual_label.setText("Teleportation Cam đang truyền hình")
            if self.worker is None:
                self._auto_camera = True
                self._toggle_camera()
        else:
            self.virtual_label.setText("Teleportation Cam đang chờ cuộc gọi")
            if self._auto_camera:
                self._stop_camera(restart_on_request=True)

    def _error(self, message):
        self._virtual_requested = False
        self.status.setText("Lỗi • " + message)
        self.warning.setText(message)
        # Non-modal: capture errors never block worker shutdown or flood modal dialogs.

    def _finished(self):
        if self.worker is None:
            return
        self.worker.deleteLater()
        self.worker = None
        self.motion_window.close()
        self.motion_button.setEnabled(False)
        self.motion_active = False
        self.scan_window.close()
        self.scan_button.setEnabled(False)
        self._auto_camera = False
        self.windows_output.set_forwarding(False)
        self._virtual_requested = False
        self._set_running(False)
        self.camera_button.setEnabled(True)
        self.live_label.setText("Camera đang tắt")
        self.metrics.setText("")
        self.video.clear()
        self.output_window.video.clear()
        self.saved_background = None
        self._pending_background = None
        self._background_input_ready = False
        self.background_view.clear()
        self._sync_idle_background()
        self.progress.setValue(0)
        self.gesture_label.setText("Đang chờ camera")
        if not self._closing:
            self.status.setText("Đã nhả webcam cho ứng dụng khác.")
        if self._closing:
            self.close()
        elif self._retry_on_release and self.windows_output.active and self._last_demand:
            self._retry_on_release = False
            self._auto_camera = True
            self._toggle_camera()

    def _poll(self):
        if self.worker is None:
            return
        packet = self.worker.take_packet()
        if packet is None:
            return
        self.video.set_frame(packet.frame)
        if self.output_window.isVisible():
            self.output_window.video.set_frame(packet.output)
        h, w = packet.frame.shape[:2]
        self.live_label.setText("Đang kết nối lại webcam" if packet.reconnecting else "Camera đang bật")
        self.metrics.setText("" if packet.reconnecting else f"{packet.fps:.0f} FPS · {w} × {h}")
        self.metrics.setToolTip(f"AI {packet.inference_ms:.0f} ms · Độ trễ {packet.latency_ms:.0f} ms")
        state = {"VISIBLE": "Đang hiển thị", "DISAPPEARING": "Đang biến mất", "HIDDEN": "Đã ẩn", "APPEARING": "Đang xuất hiện"}.get(packet.state, packet.state)
        locked = packet.privacy_locked
        if locked:
            state = "Đã tự khóa ẩn" if packet.away_locked else "Đã khóa ẩn"
        elif packet.away_remaining is not None:
            state = f"Tự khóa ẩn sau {packet.away_remaining} giây"
        if packet.reconnecting:
            state = "Đang kết nối lại webcam"
        self.state_label.setText(state)
        self.tray_lock.setEnabled(not locked and self.camera_button.isEnabled())
        if self.tray is not None:
            tooltip = f"{APP_NAME} • {state}"
            if tooltip != self.tray.toolTip():
                self.tray.setToolTip(tooltip)
        self.gesture_hint.setVisible(not locked)
        self.teleport_button.setText("Hiện lại (F9)" if locked else "Dịch chuyển (F9)")
        self.teleport_button.setEnabled(not locked or (packet.background_ready and self.settings.enabled))
        if locked:
            self.gesture_label.setText("Cử chỉ tạm dừng. Bấm F8 để hiện ngay." if packet.background_ready
                                       else "Chưa có nền. Bấm F8 để hiện ngay.")
        else:
            self.gesture_label.setText(packet.gesture)
        self.score_label.setText(f"{packet.score * 100:.0f}%")
        self.progress.setValue(0 if locked else round(packet.progress * 100))
        self.background_label.setText(packet.background)
        ready = not packet.reconnecting and self.camera_button.isEnabled()
        scanning = self.scan_window.session is not None
        recording = self.motion_window.session is not None
        self.motion_active = packet.motion_active
        self.motion_button.setEnabled(ready and not scanning)
        busy = scanning or self.motion_window.isVisible()
        self.scan_button.setEnabled(ready and not self.motion_window.isVisible())
        self.capture_button.setEnabled(ready and not busy)
        self.auto_capture_button.setEnabled(ready and not busy and self.settings.auto_background)
        self.view_background_button.setEnabled(not busy and (ready or packet.saved_background is not None))
        if scanning or recording:
            if recording:
                self.motion_window.display(packet.motion_progress)
                self.background_label.setText("Đang tạo nền động…")
            else:
                self.scan_window.display(packet)
                self.background_label.setText("Đang quét nền…")
            self.teleport_button.setEnabled(False)
            self.gesture_label.setText("Cử chỉ tạm dừng khi tạo nền.")
            self.progress.setValue(0)
            self.gesture_hint.hide()
        if self.saved_background is not packet.saved_background or self._background_input_ready != ready:
            self.saved_background = packet.saved_background
            self._background_input_ready = ready
            if self.background_window.isVisible():
                self._refresh_background_preview()
        self.capture_button.setText("Chụp lại nền trống" if packet.background_ready else "Chụp nền trống")
        self.warning.setText(packet.warning)
        if packet.virtual:
            self.virtual_label.setText("Camera ảo đang bật")

    def _help(self):
        dialog = QMessageBox(self)
        dialog.setWindowTitle(f"Trợ giúp — {APP_NAME}")
        dialog.setText("1. Bật camera, rời khung hình để tự chụp nền.\n\n"
            "2. Đưa hai ngón tay lên trán, giữ 0,5 giây để dịch chuyển. Hạ tay trước khi làm lại.\n\n"
            "F9: dịch chuyển · F10: khóa ẩn · F8: hiện ngay.\n\n"
            + ("Cuộc gọi: bật camera ảo tại đây rồi chọn OBS Virtual Camera.\n\n"
               if sys.platform == "darwin" else
               "Cuộc gọi: bật camera ảo tại đây rồi chọn Teleportation Cam trong cuộc gọi. "
               "Có thể chọn OBS Virtual Camera trong thẻ Cài đặt.\n\n")
            +
            "Camera ảo chỉ truyền hình. Muốn chia sẻ tiếng hiệu ứng, bật chia sẻ âm thanh máy.")
        dialog.setStandardButtons(QMessageBox.StandardButton.Ok)
        dialog.button(QMessageBox.StandardButton.Ok).setText("Đã hiểu")
        dialog.exec()

    def closeEvent(self, event):
        self.motion_window.close()
        self.scan_window.close()
        if self.has_tray and self.settings.close_to_tray and not self._quitting:
            self.hide()
            self.output_window.hide()
            self.background_window.hide()
            if not self._tray_hint_shown:
                self.tray.showMessage(f"{APP_NAME} vẫn đang chạy", "Bấm biểu tượng ở khay hệ thống để mở lại. Chọn Thoát để dừng camera.")
                self._tray_hint_shown = True
            event.ignore()
            return
        self.hotkeys.clear()
        self.permission_timer.stop()
        self._disarm_windows_output()
        self.background_window.close()
        if self.worker is not None and self.worker.isRunning():
            self._closing = True
            self.worker.stop()
            self.camera_button.setEnabled(False)
            self.status.setText("Đang đóng…")
            event.ignore()
        else:
            self.sound.close()
            self.output_window.close()
            if self.tray is not None:
                self.tray.hide()
            event.accept()
            if self._desktop_mode:
                QApplication.instance().quit()


def apply_theme(app: QApplication):
    QLocale.setDefault(QLocale("vi_VN"))
    app.setStyle("Fusion")
    font = QFont(FONT_FAMILY, 11)
    font.setStyleHint(QFont.StyleHint.SansSerif)
    app.setFont(font)
    # Qt class-specific defaults otherwise override the application font for
    # menus and dialogs. The same family also drives QPainter text in VideoView.
    for widget_class in ("QWidget", "QLabel", "QPushButton", "QComboBox", "QAbstractSpinBox",
                         "QMenu", "QMenuBar", "QMessageBox", "QFileDialog", "QTipLabel"):
        app.setFont(font, widget_class)
    QToolTip.setFont(font)
    app.setStyleSheet(STYLE.replace("__ASSETS__", (resource_root() / "assets").as_posix()))
