"""Exercise real Windows registration and Qt dispatch without sending keystrokes."""
import ctypes
from ctypes import wintypes
import sys

from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
import pytest

from animecam.hotkeys import EffectHotkeys, MOD_NOREPEAT, PRESETS, WM_HOTKEY


@pytest.mark.skipif(sys.platform != "win32", reason="Windows desktop integration")
def test_windows_hotkeys_dispatch_and_release():
    app = QApplication.instance() or QApplication([])
    commands = []
    hotkeys = EffectHotkeys(app, commands.append)
    user32 = hotkeys.user32
    user32.PostThreadMessageW.argtypes = (wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    user32.PostThreadMessageW.restype = wintypes.BOOL
    thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
    app.processEvents()
    try:
        for preset in PRESETS:
            if hotkeys.register(preset) is None:
                break
        else:
            pytest.skip("Windows shortcut registration unavailable in this desktop session")
        registered = list(hotkeys.bindings.items())
        identifier, (_, keys) = registered[0]

        # Reserve one key ourselves, then verify the app rolls back the set
        # rather than leaving only the first shortcut registered.
        hotkeys.clear()
        owner_id = 0xA420
        _, (_, conflicting_keys) = registered[1]
        assert user32.RegisterHotKey(None, owner_id, PRESETS[preset] | MOD_NOREPEAT, conflicting_keys >> 16)
        try:
            assert hotkeys.register(preset) == f"{preset}+F9"
            assert not hotkeys.bindings
            assert user32.RegisterHotKey(None, owner_id + 1, PRESETS[preset] | MOD_NOREPEAT, keys >> 16)
            assert user32.UnregisterHotKey(None, owner_id + 1)
        finally:
            user32.UnregisterHotKey(None, owner_id)

        assert hotkeys.register(preset) is None
        for hotkey_id, (_, chord) in registered:
            assert user32.PostThreadMessageW(thread_id, WM_HOTKEY, hotkey_id, chord)
        QTest.qWait(30)
        assert commands == ["restore", "trigger", "hide"]

        hotkeys.clear()
        assert user32.PostThreadMessageW(thread_id, WM_HOTKEY, identifier, keys)
        QTest.qWait(30)
        assert commands == ["restore", "trigger", "hide"]
    finally:
        hotkeys.clear()
