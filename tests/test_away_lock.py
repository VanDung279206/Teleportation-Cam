import numpy as np
import pytest

from animecam.away_lock import AwayLock
from animecam.config import Settings


EMPTY = np.zeros((16, 16), np.float32)


def sample(timer, when, mask=EMPTY, *, delay=3, tracked=False, fresh=True):
    return timer.update(delay, when, mask, tracked=tracked, fresh=fresh)


def test_default_off_and_only_supported_delays():
    assert Settings().away_lock_seconds == 0
    with pytest.raises(ValueError):
        Settings(away_lock_seconds=-1)
    timer = AwayLock()
    for second in range(10):
        assert not sample(timer, second, delay=0)
        assert timer.remaining is None


@pytest.mark.parametrize("delay", [3, 5, 10, 30])
def test_exact_countdown_and_expiry_needs_a_fresh_mask(delay):
    timer = AwayLock()
    for second in range(delay):
        assert not sample(timer, second, delay=delay)
        assert timer.remaining == delay - second
        assert not sample(timer, second + 0.5, delay=delay, fresh=False)
    assert not sample(timer, delay, delay=delay, fresh=False)
    assert timer.remaining == 1
    assert not sample(timer, delay + 1, delay=delay)  # stale samples cannot bridge a stall
    assert timer.remaining == delay
    for second in range(1, delay):
        assert not sample(timer, delay + 1 + second, delay=delay)
    assert sample(timer, delay + 1 + delay, delay=delay)
    assert timer.remaining is None


@pytest.mark.parametrize("interruption", [
    {"tracked": True, "fresh": False},
    {"mask": np.ones_like(EMPTY)},
    {"mask": np.full_like(EMPTY, np.nan)},
    {"delay": 0},
])
def test_interruption_cancels_countdown(interruption):
    timer = AwayLock()
    for second in range(3):
        assert not sample(timer, second)
    assert not sample(timer, 3, **interruption)
    assert timer.remaining is None
    assert not sample(timer, 4)
    assert timer.remaining == 3


def test_shortening_delay_and_non_monotonic_frames_restart_the_clock():
    timer = AwayLock()
    for second in range(5):
        assert not sample(timer, second, delay=10)
    assert not sample(timer, 5)
    assert timer.remaining == 3
    assert not sample(timer, 6)
    assert not sample(timer, 4)
    assert timer.remaining == 3
