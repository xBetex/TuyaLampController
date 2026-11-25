#!/usr/bin/env python3
"""
Smart Lamp Controller - Minimal Mode

The absolute minimum to turn the lamp on/off and set white light or a
static color. No effects, no music sync, no ambilight — just power,
brightness/temperature, and color. Same fast-import path as fast mode
(no numpy/opencv/mss/pyaudio pulled in).
"""

import socket
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import logging
import sys
import os

# Same lock port as the other entry points — only one lamp app at a time.
_SINGLE_INSTANCE_LOCK_PORT = 47821

# Add parent directories to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'utils'))

from utils.config import Config
from core.device_manager import DeviceManager
from core.effects_engine import EffectsEngine
from utils.logger_config import setup_logging, get_logger
from src.settings_dialog import open_settings_dialog
from tabs import WhiteLightTab, ColorTab


class MinimalLampControllerUI:
    """Bare-minimum lamp controller: power, white light, and color only."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.logger = get_logger(__name__)

        self.config = Config()
        setup_logging(log_level="INFO", log_file="logs/lamp_controller.log")

        self.device_manager = DeviceManager(
            self.config.device_config,
            self.config.data_points
        )
        # EffectsEngine is only used here for its color helper (set_color_from_hex);
        # no effect is ever started, and no ambilight/audio processor gets built.
        self.effects_engine = EffectsEngine(self.device_manager, audio_processor=None)

        self.setup_ui()
        self.setup_callbacks()
        self.connect_to_device()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.logger.info("Minimal Lamp Controller UI initialized")

    def setup_ui(self):
        self.root.title(f"Smart Lamp Controller (Minimal) - {self.config.get('device.name')}")
        self.root.geometry("420x420")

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

        ttk.Button(status_frame, text="Settings", command=self.open_settings).pack(side=tk.RIGHT, padx=(0, 6))
        ttk.Button(status_frame, text="Reconnect", command=self.on_reconnect).pack(side=tk.RIGHT, padx=(0, 6))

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

    def setup_callbacks(self):
        self.device_manager.add_status_callback(self.on_device_status)
        self.device_manager.add_connection_callback(self.on_connection_change)
        self.effects_engine.add_color_callback(self.on_color_change)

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

    # Event handlers
    def on_device_status(self, status):
        self.root.after(0, self._on_device_status_main_thread, status)

    def _on_device_status_main_thread(self, status):
        if isinstance(status, str):
            self.status_var.set(status)
        elif isinstance(status, dict):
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

    def on_mode_change(self):
        self.device_manager.set_mode(self.mode_var.get())

    def on_turn_on(self):
        self.device_manager.turn_on()
        self.status_var.set("Turned ON ✅")

    def on_turn_off(self):
        self.device_manager.turn_off()
        self.status_var.set("Turned OFF 🌑")

    def on_close(self):
        self.logger.info("Closing application (minimal mode)...")
        self.device_manager.close()
        self.config.save()
        self.root.destroy()
        self.logger.info("Application closed successfully")


def main():
    """Main entry point"""
    lock_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        lock_socket.bind(('127.0.0.1', _SINGLE_INSTANCE_LOCK_PORT))
    except OSError:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "Already Running",
            "Smart Lamp Controller is already running.\n\n"
            "Close the other window first — two copies open at once fight "
            "over control of the lamp."
        )
        root.destroy()
        return

    root = tk.Tk()
    app = MinimalLampControllerUI(root)

    try:
        root.mainloop()
    except KeyboardInterrupt:
        app.on_close()
    except Exception as e:
        logging.getLogger(__name__).error(f"Unexpected error: {e}")
        app.on_close()
    finally:
        lock_socket.close()


if __name__ == "__main__":
    main()
