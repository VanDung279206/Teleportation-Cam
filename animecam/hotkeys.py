"""Register the three effect shortcuts with Windows while the camera is active."""
import ctypes
from ctypes import wintypes
import sys

from PySide6.QtCore import QAbstractNativeEventFilter

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
PRESETS = {
    "Ctrl+Shift": MOD_CONTROL | MOD_SHIFT,
    "Ctrl+Alt": MOD_CONTROL | MOD_ALT,
    "Alt+Shift": MOD_ALT | MOD_SHIFT,
}
EFFECT_KEYS = (("F8", "restore"), ("F9", "trigger"), ("F10", "hide"))


class EffectHotkeys(QAbstractNativeEventFilter):
    def __init__(self, app, on_command):
        super().__init__()
        self.app = app
        self.on_command = on_command
        self.bindings = {}
        self.user32 = None
        if sys.platform == "win32":
            self.user32 = ctypes.WinDLL("user32", use_last_error=True)
            self.user32.RegisterHotKey.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT)
            self.user32.RegisterHotKey.restype = wintypes.BOOL
            self.user32.UnregisterHotKey.argtypes = (wintypes.HWND, ctypes.c_int)
            self.user32.UnregisterHotKey.restype = wintypes.BOOL

    @property
    def supported(self):
        return self.user32 is not None

    def register(self, preset):
        self.clear()
        modifiers = PRESETS[preset]
        for offset, (key, command) in enumerate(EFFECT_KEYS):
            identifier = 0xA410 + offset
            virtual_key = 0x70 + int(key[1:]) - 1
            if not self.user32.RegisterHotKey(None, identifier, modifiers | MOD_NOREPEAT, virtual_key):
                self.clear()
                return f"{preset}+{key}"
            self.bindings[identifier] = (command, modifiers | (virtual_key << 16))
        self.app.installNativeEventFilter(self)
        return None

    def clear(self):
        if self.bindings:
            self.app.removeNativeEventFilter(self)
            for identifier in self.bindings:
                self.user32.UnregisterHotKey(None, identifier)
            self.bindings.clear()

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) in (b"windows_dispatcher_MSG", b"windows_generic_MSG"):
            event = wintypes.MSG.from_address(int(message))
            if event.message == WM_HOTKEY and not event.hWnd:
                binding = self.bindings.get(event.wParam)
                if binding is not None and (event.lParam & ~MOD_NOREPEAT) == binding[1]:
                    self.on_command(binding[0])
                    return True, 0
        return False, 0
