#!/usr/bin/env python3
"""
Smart Lamp Controller - Simple/Fast Mode with System Tray

A minimal, fast-starting window: white light, static color, and visual
effects only. Skips audio device scanning (pyaudio enumerating every input
device is the main source of startup delay) and ambilight screen capture,
so the window opens almost instantly.

Includes native Windows Taskbar / System Tray integration with minimal
resource usage (CPU 0%, idle in background) and instant response.
"""

import socket
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import logging
import sys
import os
import urllib.request

# Same lock port as the full app (improved_lamp_controller.py) — only one
# lamp app, simple or full, should hold the device connection at a time.
_SINGLE_INSTANCE_LOCK_PORT = 47821

# Add parent directories to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'utils'))

from utils.config import Config
from core.device_manager import DeviceManager
from core.effects_engine import EffectsEngine
from utils.logger_config import setup_logging, get_logger
from src.api_server import start_api_server
from src.settings_dialog import open_settings_dialog
from src.tray_manager import TrayManager
from tabs import WhiteLightTab, ColorTab, EffectsTab


class SimpleLampControllerUI:
    """Fast-starting lamp controller with Windows System Tray integration."""

    def __init__(self, root: tk.Tk, start_minimized: bool = False, enable_tray: bool = True):
        self.root = root
        self.start_minimized = start_minimized
        self.enable_tray = enable_tray
        self.is_lamp_on = False
        self.logger = get_logger(__name__)

        self.config = Config()
        self.api_token = self.config.get_or_create_api_token()
        setup_logging(log_level="INFO", log_file="logs/lamp_controller.log")

        self.device_manager = DeviceManager(
            self.config.device_config,
            self.config.data_points
        )
        self.effects_engine = EffectsEngine(self.device_manager, audio_processor=None)

        self.setup_ui()
        self.setup_callbacks()
        self.connect_to_device()

        # Start LAN API server with UI callback for single-instance show requests
        try:
            self.api_httpd, self.api_thread = start_api_server(
                self.device_manager,
                self.effects_engine,
                api_token=self.api_token,
                ui_callback=self._handle_api_ui_command
            )
            self.logger.info("LAN API started on 0.0.0.0:8765")
        except Exception as e:
            self.logger.error(f"Failed to start LAN API: {e}")

        # Start Tray Manager
        self.tray_manager = None
        if self.enable_tray:
            try:
                self.tray_manager = TrayManager(callbacks={
                    'show_window': lambda: self.root.after(0, self.show_window),
                    'hide_window': lambda: self.root.after(0, self.hide_window),
                    'toggle_window': lambda: self.root.after(0, self.toggle_window),
                    'turn_on': self.on_turn_on,
                    'turn_off': self.on_turn_off,
                    'toggle_power': self.toggle_power,
                    'set_brightness': self.set_brightness_value,
                    'set_white': self.set_white_mode,
                    'set_color': self.set_color_rgb,
                    'start_effect': self.start_effect_by_name,
                    'stop_effects': self.stop_all_effects,
                    'open_settings': lambda: self.root.after(0, self.open_settings),
                    'exit': lambda: self.root.after(0, self.quit_application),
                })
                self.tray_manager.start()
                self.logger.info("System Tray Manager started")
            except Exception as e:
                self.logger.warning(f"Could not initialize system tray: {e}")

        self.root.protocol("WM_DELETE_WINDOW", self.on_close_clicked)

        if self.start_minimized:
            self.root.withdraw()
            if self.tray_manager:
                self.tray_manager.show_balloon(
                    "Smart Lamp Controller",
                    "Running in taskbar tray. Click icon or press Ctrl+Alt+L to control."
                )

        self.logger.info("Simple Lamp Controller UI initialized")

    def setup_ui(self):
        self.root.title(f"Smart Lamp Controller (Fast) - {self.config.get('device.name')}")
        self.root.geometry("490x510")

        # Set window icon if available
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        icon_path = os.path.join(base_dir, "assets", "lamp.ico")
        if os.path.exists(icon_path):
            try:
                self.root.iconbitmap(icon_path)
            except Exception:
                pass

        main_frame = ttk.Frame(self.root, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)

        self.setup_status_bar(main_frame)
        self.setup_power_controls(main_frame)
        self.setup_mode_selection(main_frame)
        self.setup_tabs(main_frame)

    def setup_status_bar(self, parent):
        status_frame = ttk.Frame(parent)
        status_frame.pack(fill=tk.X, pady=(0, 15))

        ttk.Label(status_frame, text="Status:", font=("Arial", 9, "bold")).pack(side=tk.LEFT)
        self.status_var = tk.StringVar(value="Initializing...")
        ttk.Label(status_frame, textvariable=self.status_var, font=("Arial", 9)).pack(side=tk.LEFT, padx=(5, 10))

        ttk.Button(status_frame, text="Settings", command=self.open_settings).pack(side=tk.RIGHT, padx=(0, 4))
        ttk.Button(status_frame, text="Reconnect", command=self.on_reconnect).pack(side=tk.RIGHT, padx=(0, 4))
        if self.enable_tray:
            ttk.Button(status_frame, text="Minimizar 🗕", command=self.hide_window).pack(side=tk.RIGHT, padx=(0, 4))

    def setup_power_controls(self, parent):
        power_frame = ttk.LabelFrame(parent, text="Power Control", padding="10")
        power_frame.pack(fill=tk.X, pady=5)

        btn_frame = ttk.Frame(power_frame)
        btn_frame.pack(fill=tk.X)

        ttk.Button(btn_frame, text="Turn ON 💡", command=self.on_turn_on).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 5)
        )
        ttk.Button(btn_frame, text="Turn OFF 🌑", command=self.on_turn_off).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(5, 0)
        )

    def setup_mode_selection(self, parent):
        mode_frame = ttk.LabelFrame(parent, text="Light Mode", padding="10")
        mode_frame.pack(fill=tk.X, pady=5)

        self.mode_var = tk.StringVar(value="white")
        mode_btn_frame = ttk.Frame(mode_frame)
        mode_btn_frame.pack(fill=tk.X)

        ttk.Radiobutton(
            mode_btn_frame, text="White Light", variable=self.mode_var,
            value="white", command=self.on_mode_change
        ).pack(side=tk.LEFT, padx=10)
        ttk.Radiobutton(
            mode_btn_frame, text="Color Light", variable=self.mode_var,
            value="colour", command=self.on_mode_change
        ).pack(side=tk.LEFT, padx=10)

    def setup_tabs(self, parent):
        self.notebook = ttk.Notebook(parent)
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=10)

        self.white_tab = WhiteLightTab(self.notebook, self)
        self.white_tab.setup()

        self.color_tab = ColorTab(self.notebook, self)
        self.color_tab.setup()

        self.effects_tab = EffectsTab(self.notebook, self)
        self.effects_tab.setup()

    def setup_callbacks(self):
        self.device_manager.add_status_callback(self.on_device_status)
        self.device_manager.add_connection_callback(self.on_connection_change)
        self.effects_engine.add_color_callback(self.on_color_change)
        self.effects_engine.add_status_callback(self.on_effect_status)

    def connect_to_device(self):
        def connect_thread():
            if self.device_manager.connect():
                self.logger.info("Successfully connected to device")
            else:
                self.logger.error("Failed to connect to device")
        threading.Thread(target=connect_thread, daemon=True).start()

    def on_reconnect(self):
        def _reconn():
            self.status_var.set("Reconnecting...")
            self.device_manager.reconnect()
        threading.Thread(target=_reconn, daemon=True).start()

    def open_settings(self):
        """Open the device settings dialog (IP + local_key)"""
        open_settings_dialog(self)

    # Window show/hide controls
    def show_window(self):
        """Restores and brings the main window to the foreground."""
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def hide_window(self):
        """Hides the window to the system tray without disconnecting."""
        self.root.withdraw()
        if self.tray_manager:
            self.tray_manager.show_balloon(
                "Smart Lamp Controller",
                "O controlador continua na barra de tarefas (bandeja). Clique para abrir."
            )

    def toggle_window(self):
        """Toggles window visibility."""
        if self.root.state() == "withdrawn" or not self.root.winfo_viewable():
            self.show_window()
        else:
            self.hide_window()

    def _handle_api_ui_command(self, action: str):
        if action == "show":
            self.root.after(0, self.show_window)
        elif action == "hide":
            self.root.after(0, self.hide_window)
        elif action == "toggle":
            self.root.after(0, self.toggle_window)

    def toggle_power(self):
        """Toggles lamp power accurately based on current state."""
        if self.is_lamp_on:
            self.on_turn_off()
        else:
            self.on_turn_on()

    def set_brightness_value(self, val: int):
        """Quick brightness adjustment from tray."""
        if not self.is_lamp_on:
            self.device_manager.turn_on()
            self.is_lamp_on = True
        self.device_manager.set_brightness(val)
        def _update_ui():
            if hasattr(self, 'white_tab') and hasattr(self.white_tab, 'brightness_var'):
                self.white_tab.brightness_var.set(val)
            self.status_var.set(f"Brightness: {val // 10}%")
        self.root.after(0, _update_ui)
        if self.tray_manager:
            self.tray_manager.update_status(True, f"Smart Lamp: {val // 10}%")

    def set_white_mode(self, brightness: int, temperature: int):
        """Quick white light preset from tray."""
        self.effects_engine.stop_all_effects()
        self.is_lamp_on = True
        self.device_manager.set_white(brightness, temperature)
        def _update_ui():
            self._reset_effect_buttons(None)
            self.mode_var.set("white")
            if hasattr(self, 'white_tab'):
                if hasattr(self.white_tab, 'brightness_var'):
                    self.white_tab.brightness_var.set(brightness)
                if hasattr(self.white_tab, 'temp_var'):
                    self.white_tab.temp_var.set(temperature)
            self.status_var.set("White Light ✅")
        self.root.after(0, _update_ui)
        if self.tray_manager:
            self.tray_manager.update_status(True, "Smart Lamp: White ✅")

    def set_color_rgb(self, r: int, g: int, b: int):
        """Quick color preset from tray."""
        self.effects_engine.stop_all_effects()
        self.is_lamp_on = True
        self.device_manager.set_color(r, g, b)
        def _update_ui():
            self._reset_effect_buttons(None)
            self.mode_var.set("colour")
            self.status_var.set(f"Color: RGB({r},{g},{b})")
            if hasattr(self, 'color_preview'):
                hex_c = f"#{r:02x}{g:02x}{b:02x}"
                self.color_preview.config(bg=hex_c)
        self.root.after(0, _update_ui)
        if self.tray_manager:
            self.tray_manager.update_status(True, "Smart Lamp: Color ✅")

    def start_effect_by_name(self, name: str):
        """Quick effect start from tray."""
        if not self.is_lamp_on:
            self.device_manager.turn_on()
            self.is_lamp_on = True
        self.mode_var.set("colour")
        if name == "rainbow":
            self.effects_engine.start_rainbow_effect()
            if hasattr(self, 'rainbow_btn'):
                self._reset_effect_buttons('rainbow')
                self.rainbow_btn.config(text="Stop Rainbow ⏹")
        elif name == "blinker":
            self.effects_engine.start_blinker_effect()
            if hasattr(self, 'blinker_btn'):
                self._reset_effect_buttons('blinker')
                self.blinker_btn.config(text="Stop Blinker ⏹")
        elif name == "strobe":
            self.effects_engine.start_strobe_effect()
            if hasattr(self, 'strobe_btn'):
                self._reset_effect_buttons('strobe')
                self.strobe_btn.config(text="Stop Strobe ⏹")
        elif name == "white_strobe":
            self.effects_engine.start_white_strobe_effect()
            if hasattr(self, 'white_strobe_btn'):
                self._reset_effect_buttons('white_strobe')
                self.white_strobe_btn.config(text="Stop White Strobe ⏹")

    def stop_all_effects(self):
        """Stops all running visual effects."""
        self.effects_engine.stop_all_effects()
        self._reset_effect_buttons(None)

    # Event handlers
    def on_device_status(self, status):
        self.root.after(0, self._on_device_status_main_thread, status)

    def _on_device_status_main_thread(self, status):
        if isinstance(status, str):
            self.status_var.set(status)
            lower_s = status.lower()
            if "on" in lower_s and "connect" not in lower_s:
                self.is_lamp_on = True
                if self.tray_manager:
                    self.tray_manager.update_status(True, f"Smart Lamp: {status}")
            elif "off" in lower_s:
                self.is_lamp_on = False
                if self.tray_manager:
                    self.tray_manager.update_status(False, f"Smart Lamp: {status}")
        elif isinstance(status, dict):
            if 'is_on' in status:
                self.is_lamp_on = bool(status['is_on'])
                if self.tray_manager:
                    self.tray_manager.update_status(self.is_lamp_on, f"Smart Lamp: {'ON' if self.is_lamp_on else 'OFF'}")
            if 'mode' in status:
                self.mode_var.set(status['mode'])
            if 'brightness' in status and hasattr(self, 'brightness_var'):
                self.brightness_var.set(status['brightness'])
            if 'temperature' in status and hasattr(self, 'temp_var'):
                self.temp_var.set(status['temperature'])

    def on_connection_change(self, connected):
        self.root.after(0, self._on_connection_change_main_thread, connected)

    def _on_connection_change_main_thread(self, connected):
        if connected:
            self.logger.info("Device connected")
        else:
            self.logger.warning("Device disconnected")

    def on_color_change(self, hex_color):
        self.root.after(0, self._on_color_change_main_thread, hex_color)

    def _on_color_change_main_thread(self, hex_color):
        if hasattr(self, 'color_preview'):
            self.color_preview.config(bg=hex_color)

    def on_effect_status(self, status):
        self.root.after(0, lambda: self.logger.info("Effect status: %s", status))

    def _reset_effect_buttons(self, excluding=None):
        if excluding != 'rainbow' and hasattr(self, 'rainbow_btn'):
            self.rainbow_btn.config(text="Start Rainbow 🌈")
        if excluding != 'blinker' and hasattr(self, 'blinker_btn'):
            self.blinker_btn.config(text="Start Blinker 🎉")
        if excluding != 'strobe' and hasattr(self, 'strobe_btn'):
            self.strobe_btn.config(text="Start Strobe ⚡")
        if excluding != 'white_strobe' and hasattr(self, 'white_strobe_btn'):
            self.white_strobe_btn.config(text="Start White Strobe ⚡")

    def on_mode_change(self):
        self.device_manager.set_mode(self.mode_var.get())
        self.effects_engine.stop_all_effects()

    def on_turn_on(self):
        self.device_manager.turn_on()
        self.is_lamp_on = True
        self.root.after(0, lambda: self.status_var.set("Turned ON ✅"))
        if self.tray_manager:
            self.tray_manager.update_status(True, "Smart Lamp: ON ✅")

    def on_turn_off(self):
        self.effects_engine.stop_all_effects()
        self.device_manager.turn_off()
        self.is_lamp_on = False
        self.root.after(0, lambda: (self._reset_effect_buttons(None), self.status_var.set("Turned OFF 🌑")))
        if self.tray_manager:
            self.tray_manager.update_status(False, "Smart Lamp: OFF 🌑")

    def on_close_clicked(self):
        """Called when user clicks [X] on the window frame."""
        if self.enable_tray and self.tray_manager:
            self.hide_window()
        else:
            self.quit_application()

    def quit_application(self):
        """Complete application shutdown and cleanup."""
        self.logger.info("Closing application (fast mode)...")
        if self.tray_manager:
            try:
                self.tray_manager.stop()
            except Exception:
                pass
        self.effects_engine.cleanup()
        try:
            if hasattr(self, 'api_httpd') and self.api_httpd:
                self.api_httpd.shutdown()
                self.api_httpd.server_close()
        except Exception:
            pass
        self.device_manager.close()
        self.config.save()
        self.root.destroy()
        self.logger.info("Application closed successfully")


def main(start_minimized: bool = False):
    """Main entry point"""
    lock_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        lock_socket.bind(('127.0.0.1', _SINGLE_INSTANCE_LOCK_PORT))
    except OSError:
        # Another instance is already running — signal it to restore its window
        try:
            req = urllib.request.Request(
                "http://127.0.0.1:8765/window/show",
                data=b"{}",
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=1.0) as resp:
                if resp.status == 200:
                    print("Smart Lamp Controller is already running. Restored existing window.")
                    return
        except Exception:
            pass

        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "Already Running",
            "Smart Lamp Controller is already running.\n\n"
            "Look for the lamp icon in your Windows Taskbar System Tray "
            "(near the clock) or close the other window."
        )
        root.destroy()
        return

    # Check CLI arguments
    if "--minimized" in sys.argv or "--tray" in sys.argv:
        start_minimized = True

    root = tk.Tk()
    app = SimpleLampControllerUI(root, start_minimized=start_minimized)

    try:
        root.mainloop()
    except KeyboardInterrupt:
        app.quit_application()
    except Exception as e:
        logging.getLogger(__name__).error(f"Unexpected error: {e}")
        app.quit_application()
    finally:
        try:
            lock_socket.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
