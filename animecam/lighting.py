"""Estimate one brightness offset. Render exclusively from the saved background."""
import cv2
import numpy as np


SAMPLE_SIZE = (160, 96)
SAMPLE_INTERVAL = 0.20
MAX_OFFSET = 18


def _luma(image):
    small = cv2.resize(image, SAMPLE_SIZE, interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)


def _estimate_offset(reference, frame, mask):
    if not np.isfinite(mask).all():
        return None
    luma = _luma(frame)
    occupied = cv2.resize((mask > 0.08).astype(np.float32), SAMPLE_SIZE, interpolation=cv2.INTER_AREA)
    safe = cv2.dilate((occupied > 0.02).astype(np.uint8), np.ones((9, 9), np.uint8)) == 0
    safe &= (reference >= 12) & (reference <= 243) & (luma >= 6) & (luma <= 249)
    difference = luma - reference
    tiles = []
    tile_width, tile_height = SAMPLE_SIZE[0] // 4, SAMPLE_SIZE[1] // 4
    for y in range(4):
        for x in range(4):
            area = (slice(y * tile_height, (y + 1) * tile_height),
                    slice(x * tile_width, (x + 1) * tile_width))
            samples = difference[area][safe[area]]
            if samples.size < tile_width * tile_height * 0.65:
                continue
            offset = float(np.median(samples))
            if np.mean(np.abs(samples - offset) <= 5) >= 0.85:
                tiles.append((offset, (y // 2, x // 2)))
    if len(tiles) < 7:
        return None
    target = float(np.median([offset for offset, _ in tiles]))
    matching = [quadrant for offset, quadrant in tiles if abs(offset - target) <= 3]
    if abs(target) > MAX_OFFSET or len(matching) < max(7, len(tiles) * 0.8) or len(set(matching)) < 3:
        return None
    return target


class BackgroundLighting:
    def __init__(self):
        self.reset()

    def reset(self):
        self._saved = self._reference = self._rendered = None
        self._offset = 0.0
        self.pause()

    def pause(self):
        self._last_sample = self._candidate = None
        self._matches = 0

    def image(self, saved):
        return self._rendered if saved is self._saved else saved

    def adjust_motion(self, image):
        offset = round(self._offset)
        if not offset:
            return image
        return cv2.add(image, (offset, offset, offset, 0))

    def update(self, saved, frame, mask, now):
        if saved is None:
            self.reset()
            return
        if saved is not self._saved:
            self.reset()
            self._saved = self._rendered = saved
            self._reference = _luma(saved)
        if self._last_sample is not None:
            elapsed = now - self._last_sample
            if elapsed < SAMPLE_INTERVAL:
                return
            if elapsed > SAMPLE_INTERVAL * 3:
                self.pause()  # evidence from before a stalled stream has expired
        self._last_sample = now
        target = _estimate_offset(self._reference, frame, mask)
        if target is None or self._candidate is None or abs(target - self._candidate) > 2:
            self._candidate = target
            self._matches = 1 if target is not None else 0
            return
        self._matches += 1
        if self._matches < 3:
            return
        previous = round(self._offset)
        delta = target - self._offset
        self._offset += delta if abs(delta) < 0.6 else max(-2, min(2, delta * 0.35))
        offset = round(self._offset)
        if offset != previous:
            # A single bounded LUT is applied uniformly to the saved BGR image.
            # Webcam pixels, the person mask and tile positions never reach the output.
            table = np.clip(np.arange(256, dtype=np.int16) + offset, 0, 255).astype(np.uint8)
            self._rendered = cv2.LUT(saved, table) if offset else saved
