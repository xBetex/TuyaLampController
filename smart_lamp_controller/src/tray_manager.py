"""
Windows System Tray Manager for Smart Lamp Controller.
Provides a native Win32 system tray icon, context menu, and optional hotkey
with minimal memory footprint and zero external dependencies.
"""

import os
import sys
import threading
import ctypes
from ctypes import wintypes
import logging

logger = logging.getLogger(__name__)

# Win32 Constants
WM_USER = 0x0400
WM_TRAYMESSAGE = WM_USER + 20
WM_HOTKEY = 0x0312
WM_COMMAND = 0x0111
WM_DESTROY = 0x0002
WM_NULL = 0x0000

WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205

NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002

NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004
NIF_INFO = 0x00000010

NIIF_INFO = 0x00000001

MF_STRING = 0x00000000
MF_POPUP = 0x00000010
MF_SEPARATOR = 0x00000800
MF_CHECKED = 0x00000008
MF_UNCHECKED = 0x00000000

TPM_RETURNCMD = 0x0100
TPM_RIGHTBUTTON = 0x0002

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000

IMAGE_ICON = 1
LR_LOADFROMFILE = 0x00000010

WNDPROCTYPE = ctypes.WINFUNCTYPE(
    ctypes.c_ssize_t,
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM
)

# Structs
class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ('cbSize', wintypes.UINT),
        ('style', wintypes.UINT),
        ('lpfnWndProc', WNDPROCTYPE),
        ('cbClsExtra', ctypes.c_int),
        ('cbWndExtra', ctypes.c_int),
        ('hInstance', wintypes.HINSTANCE),
        ('hIcon', wintypes.HICON),
        ('hCursor', wintypes.HICON),
        ('hbrBackground', wintypes.HBRUSH),
        ('lpszMenuName', wintypes.LPCWSTR),
        ('lpszClassName', wintypes.LPCWSTR),
        ('hIconSm', wintypes.HICON),
    ]

class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ('cbSize', wintypes.DWORD),
        ('hWnd', wintypes.HWND),
        ('uID', wintypes.UINT),
        ('uFlags', wintypes.UINT),
        ('uCallbackMessage', wintypes.UINT),
        ('hIcon', wintypes.HICON),
        ('szTip', wintypes.WCHAR * 128),
        ('dwState', wintypes.DWORD),
        ('dwStateMask', wintypes.DWORD),
        ('szInfo', wintypes.WCHAR * 256),
        ('uTimeoutOrVersion', wintypes.UINT),
        ('szInfoTitle', wintypes.WCHAR * 64),
        ('dwInfoFlags', wintypes.DWORD),
        ('guidItem', ctypes.c_byte * 16),
        ('hBalloonIcon', wintypes.HICON),
    ]


class TrayManager:
    """Manages the Windows notification icon, tray menu, and global hotkeys."""

    # Menu command IDs
    CMD_TURN_ON = 1001
    CMD_TURN_OFF = 1002
    CMD_TOGGLE_POWER = 1003

    CMD_BRIGHT_10 = 1010
    CMD_BRIGHT_25 = 1025
    CMD_BRIGHT_50 = 1050
    CMD_BRIGHT_75 = 1075
    CMD_BRIGHT_100 = 1100

    CMD_WHITE_WARM = 1201
    CMD_WHITE_DAYLIGHT = 1202
    CMD_WHITE_COOL = 1203
    CMD_WHITE_NIGHT = 1204

    CMD_COLOR_RED = 1301
    CMD_COLOR_GREEN = 1302
    CMD_COLOR_BLUE = 1303
    CMD_COLOR_YELLOW = 1304
    CMD_COLOR_PURPLE = 1305
    CMD_COLOR_ORANGE = 1306
    CMD_COLOR_CYAN = 1307

    CMD_FX_RAINBOW = 1401
    CMD_FX_BLINKER = 1402
    CMD_FX_STROBE = 1403
    CMD_FX_WHITE_STROBE = 1404
    CMD_FX_STOP = 1405

    CMD_SHOW_WINDOW = 1501
    CMD_SETTINGS = 1502
    CMD_EXIT = 1503

    def __init__(self, callbacks: dict = None, icon_dir: str = None):
        self.callbacks = callbacks or {}
        self.hwnd = None
        self.hinstance = None
        self.class_name = f"SmartLampTray_{os.getpid()}"
        self.user32 = ctypes.windll.user32
        self.kernel32 = ctypes.windll.kernel32
        self.shell32 = ctypes.windll.shell32

        self.user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        self.user32.DefWindowProcW.restype = ctypes.c_ssize_t

        self.wnd_proc_ref = WNDPROCTYPE(self._wnd_proc)

        # Asset paths
        if not icon_dir:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            icon_dir = os.path.join(os.path.dirname(base_dir), "assets")

        self.icon_on_path = os.path.join(icon_dir, "lamp.ico")
        self.icon_off_path = os.path.join(icon_dir, "lamp_off.ico")

        self.hicon_on = self._load_icon(self.icon_on_path)
        self.hicon_off = self._load_icon(self.icon_off_path)
        self.current_hicon = self.hicon_on

        self.is_running = False
        self.thread = None
        self.is_on = True
        self.current_status_text = "Smart Lamp Controller"
        self._single_click_timer = None

    def _load_icon(self, path):
        if os.path.exists(path):
            hicon = self.user32.LoadImageW(
                None,
                os.path.abspath(path),
                IMAGE_ICON,
                16,
                16,
                LR_LOADFROMFILE
            )
            if hicon:
                return hicon
        return self.user32.LoadIconW(None, 32512)

    def start(self):
        """Starts the tray icon and message pump in a background thread."""
        if self.is_running:
            return
        self.is_running = True
        self.thread = threading.Thread(target=self._run_tray_loop, daemon=True)
        self.thread.start()

    def _run_tray_loop(self):
        self.hinstance = self.kernel32.GetModuleHandleW(None)

        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self.wnd_proc_ref
        wc.hInstance = self.hinstance
        wc.lpszClassName = self.class_name

        self.user32.RegisterClassExW(ctypes.byref(wc))

        self.hwnd = self.user32.CreateWindowExW(
            0,
            self.class_name,
            "SmartLampTrayWindow",
            0,
            0,
            0,
            0,
            0,
            None,
            None,
            self.hinstance,
            None
        )

        if not self.hwnd:
            logger.error("Failed to create tray helper window")
            return

        # Add icon to notification area
        self._add_tray_icon()

        # Try registering global hotkey Ctrl+Alt+L
        try:
            self.user32.RegisterHotKey(self.hwnd, 1, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord('L'))
        except Exception as e:
            logger.debug(f"Could not register Ctrl+Alt+L hotkey: {e}")

        # Standard Win32 Message Loop
        msg = wintypes.MSG()
        while self.is_running and self.user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            self.user32.TranslateMessage(ctypes.byref(msg))
            self.user32.DispatchMessageW(ctypes.byref(msg))

        # Cleanup on exit
        try:
            self.user32.UnregisterHotKey(self.hwnd, 1)
        except Exception:
            pass
        self._remove_tray_icon()
        if self.hwnd:
            self.user32.DestroyWindow(self.hwnd)
        self.user32.UnregisterClassW(self.class_name, self.hinstance)

    def _add_tray_icon(self):
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAYMESSAGE
        nid.hIcon = self.current_hicon
        nid.szTip = self.current_status_text[:127]
        self.shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))

    def _remove_tray_icon(self):
        if self.hwnd:
            nid = NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
            nid.hWnd = self.hwnd
            nid.uID = 1
            self.shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))

    def update_status(self, is_on: bool = None, text: str = None):
        """Update tooltip text and icon (on/off)."""
        if is_on is not None:
            self.is_on = is_on
            self.current_hicon = self.hicon_on if self.is_on else self.hicon_off

        if text is not None:
            self.current_status_text = text

        if self.hwnd:
            nid = NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
            nid.hWnd = self.hwnd
            nid.uID = 1
            nid.uFlags = NIF_ICON | NIF_TIP
            nid.hIcon = self.current_hicon
            nid.szTip = self.current_status_text[:127]
            self.shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))

    def show_balloon(self, title: str, message: str):
        """Displays a Windows toast / balloon notification."""
        if not self.hwnd:
            return
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = NIF_INFO
        nid.szInfo = message[:255]
        nid.szInfoTitle = title[:63]
        nid.dwInfoFlags = NIIF_INFO
        self.shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))

    def stop(self):
        """Stops tray manager and cleans up."""
        self.is_running = False
        if self.hwnd:
            self.user32.PostMessageW(self.hwnd, WM_DESTROY, 0, 0)
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.0)

    def _wnd_proc(self, hwnd, msg, wparam, lparam):
        if msg == WM_HOTKEY:
            # Hotkey pressed (Ctrl+Alt+L) -> Toggle power
            self._dispatch_callback('toggle_power')
            return 0

        elif msg == WM_TRAYMESSAGE:
            event = lparam & 0xFFFF
            if event == WM_LBUTTONUP:
                # Single click: Toggle / Show window
                self._dispatch_callback('toggle_window')
            elif event == WM_LBUTTONDBLCLK:
                # Double click: Show window
                self._dispatch_callback('show_window')
            elif event == WM_RBUTTONUP:
                # Right click: Show context menu
                self._show_context_menu()
            return 0

        elif msg == WM_DESTROY:
            self.user32.PostQuitMessage(0)
            return 0

        return self.user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _show_context_menu(self):
        pt = wintypes.POINT()
        self.user32.GetCursorPos(ctypes.byref(pt))

        hMenu = self.user32.CreatePopupMenu()

        # Power items
        self.user32.AppendMenuW(hMenu, MF_STRING, self.CMD_TURN_ON, "💡 Turn ON")
        self.user32.AppendMenuW(hMenu, MF_STRING, self.CMD_TURN_OFF, "🌑 Turn OFF")
        self.user32.AppendMenuW(hMenu, MF_SEPARATOR, 0, None)

        # Brightness submenu
        hBright = self.user32.CreatePopupMenu()
        self.user32.AppendMenuW(hBright, MF_STRING, self.CMD_BRIGHT_10, "10% (Night Light)")
        self.user32.AppendMenuW(hBright, MF_STRING, self.CMD_BRIGHT_25, "25% (Dim)")
        self.user32.AppendMenuW(hBright, MF_STRING, self.CMD_BRIGHT_50, "50% (Medium)")
        self.user32.AppendMenuW(hBright, MF_STRING, self.CMD_BRIGHT_75, "75% (Bright)")
        self.user32.AppendMenuW(hBright, MF_STRING, self.CMD_BRIGHT_100, "100% (Maximum)")
        self.user32.AppendMenuW(hMenu, MF_POPUP, hBright, "☀️ Brightness")

        # White mode submenu
        hWhite = self.user32.CreatePopupMenu()
        self.user32.AppendMenuW(hWhite, MF_STRING, self.CMD_WHITE_WARM, "Warm White (2700K)")
        self.user32.AppendMenuW(hWhite, MF_STRING, self.CMD_WHITE_DAYLIGHT, "Daylight (4000K)")
        self.user32.AppendMenuW(hWhite, MF_STRING, self.CMD_WHITE_COOL, "Cool White (6500K)")
        self.user32.AppendMenuW(hWhite, MF_STRING, self.CMD_WHITE_NIGHT, "Night Light (10%)")
        self.user32.AppendMenuW(hMenu, MF_POPUP, hWhite, "🌡️ White Light")

        # Color presets submenu
        hColor = self.user32.CreatePopupMenu()
        self.user32.AppendMenuW(hColor, MF_STRING, self.CMD_COLOR_RED, "🔴 Red")
        self.user32.AppendMenuW(hColor, MF_STRING, self.CMD_COLOR_GREEN, "🟢 Green")
        self.user32.AppendMenuW(hColor, MF_STRING, self.CMD_COLOR_BLUE, "🔵 Blue")
        self.user32.AppendMenuW(hColor, MF_STRING, self.CMD_COLOR_YELLOW, "🟡 Yellow")
        self.user32.AppendMenuW(hColor, MF_STRING, self.CMD_COLOR_PURPLE, "🟣 Purple")
        self.user32.AppendMenuW(hColor, MF_STRING, self.CMD_COLOR_ORANGE, "🟠 Orange")
        self.user32.AppendMenuW(hColor, MF_STRING, self.CMD_COLOR_CYAN, "🩵 Cyan")
        self.user32.AppendMenuW(hMenu, MF_POPUP, hColor, "🎨 Quick Colors")

        # Effects submenu
        hEffects = self.user32.CreatePopupMenu()
        self.user32.AppendMenuW(hEffects, MF_STRING, self.CMD_FX_RAINBOW, "Rainbow 🌈")
        self.user32.AppendMenuW(hEffects, MF_STRING, self.CMD_FX_BLINKER, "Blinker 🎉")
        self.user32.AppendMenuW(hEffects, MF_STRING, self.CMD_FX_STROBE, "Strobe ⚡")
        self.user32.AppendMenuW(hEffects, MF_STRING, self.CMD_FX_WHITE_STROBE, "White Strobe ⚡")
        self.user32.AppendMenuW(hEffects, MF_SEPARATOR, 0, None)
        self.user32.AppendMenuW(hEffects, MF_STRING, self.CMD_FX_STOP, "⏹ Stop Effects")
        self.user32.AppendMenuW(hMenu, MF_POPUP, hEffects, "🌈 Effects")

        self.user32.AppendMenuW(hMenu, MF_SEPARATOR, 0, None)
        self.user32.AppendMenuW(hMenu, MF_STRING, self.CMD_SHOW_WINDOW, "🪟 Show Window")
        self.user32.AppendMenuW(hMenu, MF_STRING, self.CMD_SETTINGS, "⚙️ Settings")
        self.user32.AppendMenuW(hMenu, MF_SEPARATOR, 0, None)
        self.user32.AppendMenuW(hMenu, MF_STRING, self.CMD_EXIT, "🚪 Exit")

        # Required Win32 sequence for tray context menus
        self.user32.SetForegroundWindow(self.hwnd)
        cmd = self.user32.TrackPopupMenu(
            hMenu,
            TPM_RETURNCMD | TPM_RIGHTBUTTON,
            pt.x,
            pt.y,
            0,
            self.hwnd,
            None
        )
        self.user32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        self.user32.DestroyMenu(hMenu)

        if cmd > 0:
            self._handle_menu_command(cmd)

    def _handle_menu_command(self, cmd: int):
        if cmd == self.CMD_TURN_ON:
            self._dispatch_callback('turn_on')
        elif cmd == self.CMD_TURN_OFF:
            self._dispatch_callback('turn_off')
        elif cmd == self.CMD_TOGGLE_POWER:
            self._dispatch_callback('toggle_power')

        elif cmd == self.CMD_BRIGHT_10:
            self._dispatch_callback('set_brightness', 100)
        elif cmd == self.CMD_BRIGHT_25:
            self._dispatch_callback('set_brightness', 250)
        elif cmd == self.CMD_BRIGHT_50:
            self._dispatch_callback('set_brightness', 500)
        elif cmd == self.CMD_BRIGHT_75:
            self._dispatch_callback('set_brightness', 750)
        elif cmd == self.CMD_BRIGHT_100:
            self._dispatch_callback('set_brightness', 1000)

        elif cmd == self.CMD_WHITE_WARM:
            self._dispatch_callback('set_white', 1000, 0)
        elif cmd == self.CMD_WHITE_DAYLIGHT:
            self._dispatch_callback('set_white', 1000, 500)
        elif cmd == self.CMD_WHITE_COOL:
            self._dispatch_callback('set_white', 1000, 1000)
        elif cmd == self.CMD_WHITE_NIGHT:
            self._dispatch_callback('set_white', 100, 0)

        elif cmd == self.CMD_COLOR_RED:
            self._dispatch_callback('set_color', 255, 0, 0)
        elif cmd == self.CMD_COLOR_GREEN:
            self._dispatch_callback('set_color', 0, 255, 0)
        elif cmd == self.CMD_COLOR_BLUE:
            self._dispatch_callback('set_color', 0, 0, 255)
        elif cmd == self.CMD_COLOR_YELLOW:
            self._dispatch_callback('set_color', 255, 255, 0)
        elif cmd == self.CMD_COLOR_PURPLE:
            self._dispatch_callback('set_color', 128, 0, 128)
        elif cmd == self.CMD_COLOR_ORANGE:
            self._dispatch_callback('set_color', 255, 128, 0)
        elif cmd == self.CMD_COLOR_CYAN:
            self._dispatch_callback('set_color', 0, 255, 255)

        elif cmd == self.CMD_FX_RAINBOW:
            self._dispatch_callback('start_effect', 'rainbow')
        elif cmd == self.CMD_FX_BLINKER:
            self._dispatch_callback('start_effect', 'blinker')
        elif cmd == self.CMD_FX_STROBE:
            self._dispatch_callback('start_effect', 'strobe')
        elif cmd == self.CMD_FX_WHITE_STROBE:
            self._dispatch_callback('start_effect', 'white_strobe')
        elif cmd == self.CMD_FX_STOP:
            self._dispatch_callback('stop_effects')

        elif cmd == self.CMD_SHOW_WINDOW:
            self._dispatch_callback('show_window')
        elif cmd == self.CMD_SETTINGS:
            self._dispatch_callback('open_settings')
        elif cmd == self.CMD_EXIT:
            self._dispatch_callback('exit')

    def _dispatch_callback(self, name: str, *args):
        cb = self.callbacks.get(name)
        if cb:
            try:
                cb(*args)
            except Exception as e:
                logger.error(f"Error executing callback '{name}': {e}", exc_info=True)
