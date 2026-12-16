"""Build a still background from areas revealed as the user moves."""
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True, eq=False)
class ScanPreview:
    session: object
    image: np.ndarray
    coverage: float
    hint: str
    ready: bool = False
    filled: bool = False

    @property
    def can_fill(self):
        return not self.ready and self.coverage >= 0.94


class RoomScan:
    """Keep one full-size mosaic. All measurement and history use a small grid."""

    def __init__(self, session, size):
        self.session = session
        self.size = size
        w, h = size
        scale = min(1, 320 / w, 240 / h)
        self.grid = (max(1, round(w * scale)), max(1, round(h * scale)))
        shape = self.grid[::-1]
        self._known = np.zeros(shape, bool)
        self._streak = np.zeros(shape, np.uint8)
        y, x = np.ogrid[:shape[0], :shape[1]]
        self._samples = (x * 7 + y * 3) % 11 == 0
        self._reference = np.zeros((*shape, 3), np.uint8)
        self._previous = None
        self._last = None
        self._mosaic = np.zeros((h, w, 3), np.uint8)
        self._margin = np.ones((9, 9), np.uint8)
        self._publish("Giữ webcam cố định, nghiêng người sang một bên.")

    def _publish(self, hint, *, filled=False):
        coverage = float(self._known.mean())
        ready = filled or coverage == 1
        w, h = self.size
        scale = min(1, 900 / w, 540 / h)
        size = max(1, round(w * scale)), max(1, round(h * scale))
        image = cv2.resize(self._mosaic, size, interpolation=cv2.INTER_AREA)
        if not ready:
            missing = cv2.resize((~self._known).astype(np.uint8), size, interpolation=cv2.INTER_NEAREST)
            y, x = np.ogrid[:size[1], :size[0]]
            image[missing != 0] = (88, 64, 39)
            image[(missing != 0) & ((x + y) % 20 < 6)] = (155, 115, 72)
        image.flags.writeable = False
        self.preview = ScanPreview(self.session, image, coverage, hint, ready, filled)

    def _pause(self, hint):
        self._previous = None
        self._streak.fill(0)
        if self.preview.hint != hint:
            self._publish(hint)

    def _blocked(self, mask, observation):
        # Exclude uncertain boundaries and cover landmarks even if segmentation
        # misses an individual hand or part of a face.
        occupied = cv2.resize(mask, self.grid, interpolation=cv2.INTER_AREA) > 0.015
        blocked = occupied.astype(np.uint8)
        groups = list(observation.hands)
        if observation.face is not None:
            groups.append(observation.face)
        if groups and occupied.mean() < 0.005:
            return None
        for group in groups:
            points = np.asarray([(p.x, p.y) for p in group])
            if not points.size or not np.isfinite(points).all():
                return None
            coords = (np.clip(points, 0, 1) * self.grid).astype(np.int32)
            cv2.rectangle(blocked, tuple(coords.min(axis=0)), tuple(coords.max(axis=0)), 1, -1)
        return cv2.dilate(blocked, self._margin) != 0

    def update(self, frame, mask, observation, now):
        if self.preview.ready or (self._last is not None and now - self._last < 0.095):
            return
        if self._last is not None and now - self._last > 0.45:
            self._streak.fill(0)
            self._previous = None
        self._last = now
        if not np.isfinite(mask).all():
            self._pause("Đang chờ nhận diện ổn định.")
            return
        blocked = self._blocked(mask, observation)
        if blocked is None:
            self._pause("Đang chờ nhận diện ổn định.")
            return
        small = cv2.resize(frame, self.grid, interpolation=cv2.INTER_AREA)
        if not 8 < float(small.mean()) < 247:
            self._pause("Kiểm tra ánh sáng trong phòng.")
            return

        # Estimate one bounded colour correction from overlapping room pixels.
        # Require agreement with the existing mosaic before adding a new area.
        overlap = self._known & ~blocked
        offset = np.zeros(3, np.int16)
        if self._known.any():
            if overlap.mean() < min(0.04, self._known.mean() * 0.25):
                self._pause("Di chuyển chậm hơn để thấy cả phần nền đã quét.")
                return
            # A distributed sample bounds the cost of robust colour matching.
            selected = overlap & self._samples
            if selected.sum() < 100:
                selected = overlap
            delta = cv2.subtract(self._reference, small, dtype=cv2.CV_16S)[selected]
            offset = np.rint(np.median(delta, axis=0)).astype(np.int16)
            mismatch = np.max(np.abs(delta - offset), axis=1) > 18
            if np.max(np.abs(offset)) > 24 or mismatch.mean() > 0.22:
                self._pause("Cảnh đã thay đổi. Giữ yên webcam hoặc quét lại.")
                return
        if self._previous is not None:
            stable = cv2.absdiff(small, self._previous).max(axis=2) <= 10
            self._streak[~stable] = 0
        self._previous = small
        self._streak[blocked | self._known] = 0
        self._streak[~blocked & ~self._known] += 1
        new = self._streak >= 4
        if not new.any():
            if self._known.any() and not self.preview.hint.startswith("Nghiêng"):
                self._publish("Nghiêng sang bên để lộ vùng kẻ sọc.")
            return
        lut = np.clip(np.arange(256, dtype=np.int16)[:, None] + offset, 0, 255).astype(np.uint8).reshape(256, 1, 3)
        corrected = cv2.LUT(frame, lut) if offset.any() else frame
        full = cv2.resize(new.astype(np.uint8), self.size, interpolation=cv2.INTER_NEAREST)
        cv2.copyTo(corrected, full, self._mosaic)
        self._reference[new] = cv2.LUT(small, lut)[new]
        self._known |= new
        self._publish("Kéo chuột khoanh vùng cần quét lại, hoặc dùng ảnh này." if self._known.all()
                      else "Nghiêng sang bên để lộ vùng kẻ sọc.")

    def rescan(self, bounds):
        """Re-open a selection on the reviewed image, retaining measured areas outside it."""
        if not self.preview.ready:
            return
        x1, y1, x2, y2 = bounds
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            return
        w, h = self.grid
        self._known[int(y1 * h):int(np.ceil(y2 * h)), int(x1 * w):int(np.ceil(x2 * w))] = False
        self._previous = None
        self._streak.fill(0)
        holes = cv2.resize((~self._known).astype(np.uint8), self.size, interpolation=cv2.INTER_NEAREST)
        self._mosaic[holes != 0] = 0
        self._publish("Nghiêng sang bên để lộ vùng kẻ sọc.")

    def fill(self):
        """Opt-in approximation, restricted to the remaining small gaps."""
        if not self.preview.can_fill:
            return
        holes = (~self._known).astype(np.uint8)
        patch = cv2.inpaint(self._reference, holes, 3, cv2.INPAINT_TELEA)
        full = cv2.resize(holes, self.size, interpolation=cv2.INTER_NEAREST)
        cv2.copyTo(cv2.resize(patch, self.size), full, self._mosaic)
        self._publish("Đã vá vùng thiếu từ màu xung quanh. Kiểm tra ảnh trước khi dùng.", filled=True)

    def result(self, preview):
        if not self.preview.ready or preview is not self.preview:
            raise ValueError("Hãy kiểm tra ảnh sau khi quét xong.")
        self._mosaic.flags.writeable = False
        return self._mosaic
