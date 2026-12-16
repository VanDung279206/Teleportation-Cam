"""Local room-loop recording and review controls."""
import time

from PySide6.QtCore import Qt, QTimer, QSignalBlocker
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QSlider, QVBoxLayout

from animecam.motion import BLEND, DURATION, LoopPlayer


class MotionDialog(QDialog):
    def __init__(self, parent, view):
        super().__init__(parent)
        self.setWindowTitle("Nền động")
        self.session = self.preview = self.player = None
        self.view = view
        self.timer = QTimer(self, interval=40)
        self.timer.timeout.connect(self._tick)
        self.finished.connect(self._discard)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)
        self.title = QLabel()
        self.title.setObjectName("section")
        layout.addWidget(self.title)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress)
        layout.addWidget(view, 1)
        playback = QHBoxLayout()
        self.play = QPushButton("Tạm dừng")
        self.play.clicked.connect(self._toggle_play)
        self.timeline = QSlider(Qt.Orientation.Horizontal)
        self.timeline.sliderPressed.connect(self._pause)
        self.timeline.valueChanged.connect(self._seek)
        self.position = QLabel()
        playback.addWidget(self.play)
        playback.addWidget(self.timeline, 1)
        playback.addWidget(self.position)
        layout.addLayout(playback)
        self.note = QLabel()
        self.note.setObjectName("muted")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        actions = QHBoxLayout()
        self.still = QPushButton("Dùng nền tĩnh")
        self.still.clicked.connect(self._still)
        self.record = QPushButton()
        self.record.clicked.connect(self._record)
        self.cancel = QPushButton("Đóng")
        self.cancel.clicked.connect(self.reject)
        self.apply_button = QPushButton("Dùng nền động")
        self.apply_button.setObjectName("primary")
        self.apply_button.clicked.connect(self._apply)
        for control in (self.play, self.still, self.record, self.cancel, self.apply_button):
            control.setAutoDefault(False)
        actions.addWidget(self.still)
        actions.addStretch()
        actions.addWidget(self.cancel)
        actions.addWidget(self.record)
        actions.addWidget(self.apply_button)
        layout.addLayout(actions)

    def _review(self, visible):
        for control in (self.view, self.play, self.timeline, self.position, self.apply_button):
            control.setVisible(visible)
        self.resize(740 if visible else 490, 550 if visible else 162)

    def begin(self, active):
        self._review(False)
        self.progress.hide()
        self.still.setVisible(active)
        self.record.setText("Khóa ẩn và ghi")
        self.record.setObjectName("primary")
        self.record.style().polish(self.record)
        self.record.setVisible(True)
        self.cancel.setText("Đóng")
        self.title.setText("Đang dùng nền động" if active else "Ghi 5 giây phòng trống")
        self.note.setText("Rời khung hình sau khi bấm ghi. Đoạn nền chỉ dùng trong phiên này, không thu âm.")
        self.show()
        self.raise_()
        self.activateWindow()

    def _record(self):
        worker = self.parent().worker
        if worker is None:
            return
        self._reset_preview()
        self.session = object()
        self.record.hide()
        self.still.hide()
        self.cancel.setText("Hủy")
        self._review(False)
        self.progress.setValue(0)
        self.progress.show()
        self.title.setText("Đang khóa ẩn…")
        self.note.setText("Giữ yên webcam. Nếu phát hiện người, ứng dụng chờ để ghi lại từ đầu.")
        worker.command("motion_start", self.session)

    def display(self, progress):
        if progress is None or progress.session is not self.session or self.preview is progress:
            return
        self.preview = progress
        self.title.setText(progress.message)
        self.progress.setValue(progress.percent)
        if not progress.failed and progress.clip is None:
            return
        self.record.setText("Ghi lại")
        self.record.setObjectName("")
        self.record.style().polish(self.record)
        self.record.show()
        self.progress.hide()
        self.note.setText("Đã khóa ẩn. Bấm Hủy để giữ nền cũ.")
        if progress.clip is None:
            return
        self.player = LoopPlayer(progress.clip)
        self._review(True)
        self.apply_button.setEnabled(True)
        self.note.setText("Kiểm tra cả đoạn để tránh sót người. Camera ảo vẫn đang khóa ẩn.")
        with QSignalBlocker(self.timeline):
            self.timeline.setRange(0, len(progress.clip.frames) - 1)
            self.timeline.setValue(0)
        self._resume()

    def _pause(self):
        self.timer.stop()
        self.play.setText("Phát")

    def _resume(self):
        self.play.setText("Tạm dừng")
        self.epoch = time.monotonic() - max(0.0, self.player.clip.times[self.timeline.value()] - BLEND)
        self.timer.start()
        self._tick()

    def _toggle_play(self):
        if self.timer.isActive():
            self._pause()
        elif self.player is not None:
            self._resume()

    def _show_frame(self, image, position):
        self.view.set_frame(image, mirror=self.parent().settings.mirror)
        self.position.setText(f"{position:.1f} / {DURATION:.0f} giây".replace(".", ","))

    def _tick(self):
        if self.player is None:
            return
        elapsed = time.monotonic() - self.epoch
        first, _, _ = self.player.clip.at(elapsed)
        with QSignalBlocker(self.timeline):
            self.timeline.setValue(first)
        self._show_frame(self.player.render(elapsed, full_size=False), self.player.clip.position(elapsed))

    def _seek(self, index):
        if self.player is not None:
            self._pause()
            self._show_frame(self.player.clip.decode(index), self.player.clip.times[index])

    def _apply(self):
        if self.player is not None and self.parent().worker is not None:
            self.apply_button.setEnabled(False)
            self.parent().worker.command("motion_use", self.preview)

    def _still(self):
        if self.parent().worker is not None:
            self.parent().worker.command("motion_stop")
        self.close()

    def complete(self, session, message):
        if session is self.session:
            self.session = None
            self.close()
            self.parent().status.setText(message)

    def _reset_preview(self):
        self.timer.stop()
        self.preview = self.player = None
        self.view.clear()

    def _discard(self):
        if self.session is not None and self.parent().worker is not None:
            self.parent().worker.command("motion_cancel", self.session)
        self.session = None
        self._reset_preview()
