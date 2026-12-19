"""Count down only across consecutive observations of an empty webcam view."""
import math

from animecam.background import Background


class AwayLock:
    def __init__(self):
        self.reset()

    def reset(self):
        self._delay = 0
        self._since = self._last_sample = None
        self.remaining = None

    def update(self, delay, captured, mask, *, tracked, fresh):
        """Return True once at expiry. The pipeline owns the resulting privacy lock."""
        if not delay or tracked:
            self.reset()
            return False
        # At 5 FPS, economy mode samples segmentation every 0.6 seconds.
        # A stalled camera or a changed delay must start a new countdown.
        if delay != self._delay or (self._last_sample is not None
                                    and not 0 < captured - self._last_sample <= 1.0):
            self.reset()
        if not fresh:
            return False
        if not Background.is_empty(mask, tracked):
            self.reset()
            return False
        if self._since is None:
            self._since = captured
            self._delay = delay
        self._last_sample = captured
        self.remaining = math.ceil(delay - (captured - self._since))
        if self.remaining > 0:
            return False
        self.reset()
        return True
