"""A short, reviewed room loop held in memory for one camera session."""
from bisect import bisect_right
from dataclasses import dataclass

import cv2
import numpy as np

from animecam.background import Background


DURATION = 5.0
CLEAR_SECONDS = 0.8
SAMPLE_FPS = 12
MAX_BYTES = 32 * 1024 * 1024
BLEND = 0.5


class RoomLoop:
    """Replay by capture time, dissolving the tail into the start at the seam."""

    def __init__(self, size, samples):
        self.size = size
        self.times, self.frames = zip(*samples)

    def decode(self, index):
        image = cv2.imdecode(self.frames[index], cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("Không đọc được khung hình nền.")
        return image

    def position(self, elapsed):
        return BLEND + elapsed % (DURATION - BLEND)

    def at(self, elapsed):
        t = self.position(elapsed)
        first = max(0, bisect_right(self.times, t) - 1)
        overlap = t - (DURATION - BLEND)
        if overlap < 0:
            return first, None, 0.0
        second = max(0, bisect_right(self.times, overlap) - 1)
        fraction = overlap / BLEND
        return first, second, fraction * fraction * (3 - 2 * fraction)


class LoopPlayer:
    """Each consumer has a separate two-frame decoder cache."""

    def __init__(self, clip):
        self.clip = clip
        self.cache = {}

    def _decode(self, index):
        if index not in self.cache:
            if len(self.cache) >= 2:
                self.cache.pop(next(iter(self.cache)))
            self.cache[index] = self.clip.decode(index)
        return self.cache[index]

    def render(self, elapsed, *, full_size=True):
        first, second, weight = self.clip.at(elapsed)
        image = self._decode(first)
        if second is not None:
            image = cv2.addWeighted(image, 1.0 - weight, self._decode(second), weight, 0)
        if full_size and image.shape[1::-1] != self.clip.size:
            image = cv2.resize(image, self.clip.size)
        return image


@dataclass(frozen=True, eq=False)
class MotionProgress:
    session: object
    message: str
    percent: int = 0
    clip: RoomLoop | None = None
    failed: bool = False


class RoomRecorder:
    def __init__(self, session, size):
        self.session = session
        self.size = size
        w, h = size
        scale = min(1, 1280 / w, 720 / h)
        self.encode_size = max(1, round(w * scale)), max(1, round(h * scale))
        self._reset("Rời khung hình và giữ webcam cố định.")

    def _reset(self, message, *, failed=False):
        self.progress = MotionProgress(self.session, message, failed=failed)
        self._clear_since = self._start = self._last = self._anchor = None
        self._samples = []
        self._bytes = 0

    @property
    def recording(self):
        return self.progress.clip is None and not self.progress.failed

    def update(self, frame, mask, observation, now):
        if not self.recording:
            return
        tracked = bool(observation.hands) or observation.face is not None
        # Check every incoming frame, including those between JPEG samples.
        if not Background._auto_empty(mask, tracked):
            self._reset("Có người trong hình. Đang chờ phòng trống…")
            return
        if self._last is not None and not 0 < now - self._last <= 0.4:
            self._reset("Webcam bị gián đoạn. Đang chờ ghi lại…")
            return
        self._last = now
        thumb = cv2.resize(frame, (128, 72), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(thumb, cv2.COLOR_BGR2GRAY)
        if not 8 < gray.mean() < 247:
            self._reset("Hình quá sáng hoặc quá tối.")
            return
        if self._clear_since is None:
            self._clear_since, self._anchor = now, gray
        # Small areas such as moving curtains are intentional. Reject broad changes.
        if np.mean(cv2.absdiff(gray, self._anchor) > 32) > 0.25:
            self._reset("Cảnh thay đổi nhiều. Giữ yên webcam.")
            return
        if now - self._clear_since < CLEAR_SECONDS:
            self.progress = MotionProgress(self.session, "Phòng trống. Chuẩn bị ghi…")
            return
        if self._start is None:
            self._start = now
        elapsed = now - self._start
        if elapsed >= DURATION:
            if len(self._samples) < 20:
                self._reset("Webcam quá chậm. Hãy ghi lại.", failed=True)
                return
            clip = RoomLoop(self.size, self._samples)
            self.progress = MotionProgress(self.session, "Xem lại trước khi dùng.", 100, clip)
            self._samples = []
            return
        if self._samples and int(elapsed * SAMPLE_FPS) == int(self._samples[-1][0] * SAMPLE_FPS):
            return
        if self.encode_size != self.size:
            frame = cv2.resize(frame, self.encode_size, interpolation=cv2.INTER_AREA)
        try:
            ok, data = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        except cv2.error:
            ok = False
        if not ok or self._bytes + data.nbytes > MAX_BYTES:
            self._reset("Không tạo được nền động trong giới hạn bộ nhớ.", failed=True)
            return
        self._bytes += data.nbytes
        data.flags.writeable = False
        self._samples.append((elapsed, data))
        title = f"Đang ghi · {elapsed:.1f} / 5 giây".replace(".", ",")
        self.progress = MotionProgress(self.session, title, int(100 * elapsed / DURATION))
