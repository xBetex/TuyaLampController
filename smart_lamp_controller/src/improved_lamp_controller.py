#!/usr/bin/env python3
"""
Smart Lamp Controller - Main GUI

Owns the shared window chrome (status bar, power controls, live preview,
mode selection, settings dialog, connection handling) and composes the
tab modules in tabs/ for everything feature-specific (white light, static
color, effects, music sync, ambilight).
"""

import socket
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import logging
import time
import sys
import os

# Loopback-only port used purely as a single-instance lock (not the REST API port).
_SINGLE_INSTANCE_LOCK_PORT = 47821

if os.environ.get("DISPLAY") is None and os.name == "nt":
    tk.Tk().withdraw()

# Add parent directories to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'utils'))

# Import modular components
from utils.config import Config
from core.device_manager import DeviceManager
from core.audio_processor import AudioProcessor, AUDIO_AVAILABLE
from core.ambilight_processor import AMBILIGHT_AVAILABLE
from core.effects_engine import EffectsEngine
from utils.logger_config import setup_logging, get_logger
from src.api_server import start_api_server
from src.settings_dialog import open_settings_dialog
from tabs import WhiteLightTab, ColorTab, EffectsTab, AmbilightTab, AudioTab, AUDIO_TAB_AVAILABLE


class LampControllerUI:
    """Main UI class for the Smart Lamp Controller"""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.logger = get_logger(__name__)

        # Initialize configuration
        self.config = Config()
        self.api_token = self.config.get_or_create_api_token()

        # Setup logging
        setup_logging(
            log_level="INFO",
            log_file="logs/lamp_controller.log"
        )

        # Initialize core components
        self.device_manager = DeviceManager(
            self.config.device_config,
            self.config.data_points
        )
        self.audio_processor = AudioProcessor(self.config.audio_config)
        self.effects_engine = EffectsEngine(
            self.device_manager,
            self.audio_processor
        )

        # Setup UI
        self.setup_ui()
        self.setup_callbacks()

        # Start connection
        self.connect_to_device()

        # Start LAN REST API (no music sync) for Android/remote control
        try:
            self.api_httpd, self.api_thread = start_api_server(
                self.device_manager,
                self.effects_engine,
                api_token=self.api_token,
            )
            self.logger.info("LAN API started on 0.0.0.0:8765")
        except Exception as e:
            self.logger.error(f"Failed to start LAN API: {e}")

        # Setup window close handler
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.logger.info("Lamp Controller UI initialized")

    def setup_ui(self):
        """Setup the main UI layout"""
        # Window configuration
        self.root.title(f"Smart Lamp Controller - {self.config.get('device.name')}")
        self.root.geometry(
            f"{self.config.get('ui.window_width', 650)}x{self.config.get('ui.window_height', 750)}"
        )

        # Main container
        main_frame = ttk.Frame(self.root, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)

        self.setup_status_bar(main_frame)
        self.setup_power_controls(main_frame)
        self.setup_live_preview(main_frame)
        self.setup_mode_selection(main_frame)
        self.setup_tabs(main_frame)

        self.logger.info("UI setup completed")

    def setup_status_bar(self, parent):
        """Setup status bar"""
        status_frame = ttk.Frame(parent)
        status_frame.pack(fill=tk.X, pady=(0, 15))

        ttk.Label(
            status_frame,
            text="Status:",
            font=("Arial", 9, "bold")
        ).pack(side=tk.LEFT)

        self.status_var = tk.StringVar(value="Initializing...")
        ttk.Label(
            status_frame,
            textvariable=self.status_var,
            font=("Arial", 9)
        ).pack(side=tk.LEFT, padx=(5, 10))

        # Connection tools
        ttk.Button(status_frame, text="Check Connection", command=self.on_check_connection).pack(side=tk.RIGHT)
        ttk.Button(status_frame, text="Settings", command=self.open_settings).pack(side=tk.RIGHT, padx=(0, 6))
        ttk.Button(status_frame, text="Reconnect", command=self.on_reconnect).pack(side=tk.RIGHT, padx=(0, 6))

    def setup_power_controls(self, parent):
        """Setup power control buttons"""
        power_frame = ttk.LabelFrame(parent, text="Power Control", padding="10")
        power_frame.pack(fill=tk.X, pady=5)

        btn_frame = ttk.Frame(power_frame)
        btn_frame.pack(fill=tk.X)

        ttk.Button(
            btn_frame,
            text="Turn ON 💡",
            command=self.on_turn_on
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 5))

        ttk.Button(
            btn_frame,
            text="Turn OFF 🌑",
            command=self.on_turn_off
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(5, 0))

        # Force Reconnect
        ttk.Button(
            power_frame,
            text="Force Reconnect 🔄",
            command=self.on_reconnect
        ).pack(fill=tk.X, pady=(10, 0))

    def setup_live_preview(self, parent):
        """Setup live lamp preview simulation"""
        preview_frame = ttk.LabelFrame(parent, text="Live Simulation", padding="10")
        preview_frame.pack(fill=tk.X, pady=5)

        # Create a canvas to draw the lamp bulb
        self.preview_canvas = tk.Canvas(
            preview_frame,
            width=60,
            height=60,
            bg="#f0f0f0",
            highlightthickness=0
        )
        self.preview_canvas.pack(side=tk.LEFT, padx=20)

        # Draw the bulb (circle)
        self.bulb_id = self.preview_canvas.create_oval(5, 5, 55, 55, fill="#000000", outline="#666666", width=2)

        # Info labels
        info_frame = ttk.Frame(preview_frame)
        info_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        ttk.Label(info_frame, text="Current Output Color").pack(anchor=tk.W)
        self.hex_label_var = tk.StringVar(value="#000000")
        ttk.Label(info_frame, textvariable=self.hex_label_var, font=("Consolas", 10)).pack(anchor=tk.W)

        # Performance info
        self.perf_var = tk.StringVar(value="Cmd/s: -- | Queue: --")
        ttk.Label(info_frame, textvariable=self.perf_var, font=("Consolas", 8)).pack(anchor=tk.W, pady=(5, 0))

        # Stats tracking
        self._fps_counts = []
        self._last_ui_fps_time = time.monotonic()
        self.root.after(1000, self.update_ui_performance_stats)  # Start stats loop

        # Timeline Graph
        graph_frame = ttk.Frame(preview_frame)
        graph_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(20, 0))

        ttk.Label(graph_frame, text="Color History (Last 5s)").pack(anchor=tk.W)
        self.timeline_canvas = tk.Canvas(
            graph_frame,
            height=60,
            bg="#f0f0f0",
            highlightthickness=1,
            highlightbackground="#cccccc"
        )
        self.timeline_canvas.pack(fill=tk.BOTH, expand=True)

        # Initialize history list
        self.color_history = []  # List of (time, hex_color)

    def setup_mode_selection(self, parent):
        """Setup light mode selection"""
        mode_frame = ttk.LabelFrame(parent, text="Light Mode", padding="10")
        mode_frame.pack(fill=tk.X, pady=5)

        self.mode_var = tk.StringVar(value="white")
        mode_btn_frame = ttk.Frame(mode_frame)
        mode_btn_frame.pack(fill=tk.X)

        ttk.Radiobutton(
            mode_btn_frame,
            text="White Light",
            variable=self.mode_var,
            value="white",
            command=self.on_mode_change
        ).pack(side=tk.LEFT, padx=10)

        ttk.Radiobutton(
            mode_btn_frame,
            text="Color Light",
            variable=self.mode_var,
            value="colour",
            command=self.on_mode_change
        ).pack(side=tk.LEFT, padx=10)

    def setup_tabs(self, parent):
        """Setup tabbed interface, composed from tabs/"""
        self.notebook = ttk.Notebook(parent)
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=10)

        self.white_tab = WhiteLightTab(self.notebook, self)
        self.white_tab.setup()

        self.color_tab = ColorTab(self.notebook, self)
        self.color_tab.setup()

        self.effects_tab = EffectsTab(self.notebook, self)
        self.effects_tab.setup()

        if AMBILIGHT_AVAILABLE:
            self.ambilight_tab = AmbilightTab(self.notebook, self)
            self.ambilight_tab.setup()

        if AUDIO_AVAILABLE and AUDIO_TAB_AVAILABLE:
            self.audio_tab = AudioTab(self.notebook, self)
            self.audio_tab.setup()

    def setup_callbacks(self):
        """Setup callbacks between components"""
        # Device manager callbacks
        self.device_manager.add_status_callback(self.on_device_status)
        self.device_manager.add_connection_callback(self.on_connection_change)

        # Effects engine callbacks
        self.effects_engine.add_color_callback(self.on_color_change)
        self.effects_engine.add_status_callback(self.on_effect_status)

        # Audio processor callbacks (owned by the Audio tab)
        if AUDIO_AVAILABLE and hasattr(self, 'audio_tab'):
            self.audio_processor.add_level_callback(self.audio_tab.update_audio_visualization)
            self.audio_processor.add_bpm_callback(self.audio_tab.update_bpm_display)

    def connect_to_device(self):
        """Connect to the lamp device"""
        def connect_thread():
            success = self.device_manager.connect()
            if success:
                self.logger.info("Successfully connected to device")
            else:
                self.logger.error("Failed to connect to device")

        threading.Thread(target=connect_thread, daemon=True).start()

    def on_check_connection(self):
        """Check current connection in a background thread"""
        def _check():
            self.device_manager.check_connection()
        threading.Thread(target=_check, daemon=True).start()

    def on_reconnect(self):
        """Reconnect to device in a background thread"""
        def _reconn():
            self.status_var.set("Reconnecting...")
            ok = self.device_manager.reconnect()
            if ok:
                self.logger.info("Reconnected to device")
            else:
                self.logger.error("Reconnect failed")
        threading.Thread(target=_reconn, daemon=True).start()

    def open_settings(self):
        """Open the device settings dialog (IP + local_key)"""
        open_settings_dialog(self)

    # Event handlers
    def on_device_status(self, status):
        """Handle device status updates"""
        self.root.after(0, self._on_device_status_main_thread, status)

    def _on_device_status_main_thread(self, status):
        """Main thread handler for device status"""
        if isinstance(status, str):
            self.status_var.set(status)
        elif isinstance(status, dict):
            # Update UI variables from device status
            if 'mode' in status:
                self.mode_var.set(status['mode'])
            if 'brightness' in status:
                self.brightness_var.set(status['brightness'])
            if 'temperature' in status:
                self.temp_var.set(status['temperature'])

    def on_connection_change(self, connected):
        """Handle connection state changes"""
        self.root.after(0, self._on_connection_change_main_thread, connected)

    def _on_connection_change_main_thread(self, connected):
        if connected:
            self.logger.info("Device connected")
        else:
            self.logger.warning("Device disconnected")

    def on_color_change(self, hex_color):
        """Handle color change updates (Called from background threads)"""
        # PERF: Throttle at the source of the callback to avoid flooding the main thread queue
        now = time.monotonic()
        if not hasattr(self, '_last_color_callback_time'):
            self._last_color_callback_time = 0

        # Limit to ~60 updates/sec to main thread
        if now - self._last_color_callback_time < 0.016:
            return
        self._last_color_callback_time = now

        self.root.after(0, self._on_color_change_main_thread, hex_color)

    def _on_color_change_main_thread(self, hex_color):
        """Handle color change updates on the main UI thread"""
        if hasattr(self, 'color_preview'):
            self.color_preview.config(bg=hex_color)

        if hasattr(self, 'preview_canvas') and hasattr(self, 'bulb_id'):
            self.preview_canvas.itemconfig(self.bulb_id, fill=hex_color)
            # Add a "glow" effect by changing outline or just keeping it simple
            if hex_color.lower() == "#000000":
                self.preview_canvas.itemconfig(self.bulb_id, outline="#444444")
            else:
                self.preview_canvas.itemconfig(self.bulb_id, outline=hex_color)

        if hasattr(self, 'hex_label_var'):
            self.hex_label_var.set(hex_color)

        # Update Timeline
        if hasattr(self, 'timeline_canvas'):
            current_time = time.monotonic()
            self.color_history.append((current_time, hex_color))

            # Prune old history (keep last 5 seconds)
            cutoff = current_time - 5.0
            self.color_history = [x for x in self.color_history if x[0] > cutoff]

            # PERF: Only redraw if enough time has passed (e.g., 30 FPS cap)
            if not hasattr(self, '_last_timeline_draw'):
                self._last_timeline_draw = 0

            # FPS Tracking
            self._fps_counts.append(current_time)
            self._fps_counts = [t for t in self._fps_counts if current_time - t < 1.0]

            if current_time - self._last_timeline_draw > 0.05:  # Throttled to 20 FPS for timeline
                self.draw_timeline_graph(current_time)
                self._last_timeline_draw = current_time

    def update_ui_performance_stats(self):
        """Update performance statistics label periodically"""
        now = time.monotonic()

        # Calculate commands per second (target) - already pruned to 1s window in callback
        cmd_rate = len(self._fps_counts)

        # Get queue size from device manager
        q_size = self.device_manager.get_queue_size()

        # Update label
        self.perf_var.set(f"Cmd Target: {cmd_rate}/s | Queue: {q_size}")

        # Schedule next update
        self._last_ui_fps_time = now
        self.root.after(500, self.update_ui_performance_stats)

    def draw_timeline_graph(self, current_time):
        """Draw history graph on canvas (Optimized)"""
        if not self.color_history:
            return

        width = self.timeline_canvas.winfo_width()
        height = self.timeline_canvas.winfo_height()

        # Don't draw if window too small
        if width < 10:
            return

        self.timeline_canvas.delete("all")

        # Map 5 seconds to width
        time_span = 5.0

        if len(self.color_history) < 1:
            return

        # Simple algorithm to combine adjacent segments of the same color
        combined_segments = []
        if self.color_history:
            start_t, color = self.color_history[0]
            for i in range(1, len(self.color_history)):
                t, c = self.color_history[i]
                if c != color:
                    combined_segments.append((start_t, t, color))
                    start_t, color = t, c
            combined_segments.append((start_t, current_time, color))

        # Draw combined segments
        for t1, t2, color in combined_segments:
            age1 = current_time - t1
            age2 = current_time - t2

            x1 = width - (age1 / time_span) * width
            x2 = width - (age2 / time_span) * width

            x1 = max(0, x1)
            x2 = min(width, x2)

            if x2 > x1:
                # Use a small outline overlap or no outline to avoid gaps
                self.timeline_canvas.create_rectangle(x1, 0, x2 + 1, height, fill=color, outline="")

    def on_effect_status(self, status):
        """Handle effect status updates"""
        self.root.after(0, self._on_effect_status_main_thread, status)

    def _on_effect_status_main_thread(self, status):
        # Strictly sanitize to ASCII to avoid any console/file handler encoding issues (e.g., cp1252)
        try:
            safe = status.encode('ascii', errors='ignore').decode('ascii')
        except Exception:
            safe = str(status).encode('ascii', errors='ignore').decode('ascii')
        self.logger.info("Effect status: %s", safe)

        # Handle smart ambient status updates (Ambilight tab's status label)
        if hasattr(self, 'smart_status_var') and ("🎯" in status or "Smart ambient" in status or "Auto-applied" in status or "No suitable colors" in status or "No colors detected" in status):
            self.smart_status_var.set(status)

    def _reset_effect_buttons(self, excluding=None):
        """Reset all effect button labels to 'Start' text"""
        if excluding != 'rainbow' and hasattr(self, 'rainbow_btn'):
            self.rainbow_btn.config(text="Start Rainbow 🌈")
        if excluding != 'blinker' and hasattr(self, 'blinker_btn'):
            self.blinker_btn.config(text="Start Blinker 🎉")
        if excluding != 'strobe' and hasattr(self, 'strobe_btn'):
            self.strobe_btn.config(text="Start Strobe ⚡")
        if excluding != 'white_strobe' and hasattr(self, 'white_strobe_btn'):
            self.white_strobe_btn.config(text="Start White Strobe ⚡")
        if excluding != 'music' and hasattr(self, 'mic_btn'):
            self.mic_btn.config(text="Start Music Sync 🎤")
        if excluding != 'ambi' and hasattr(self, 'ambi_btn'):
            self.ambi_btn.config(text="Start Screen Sync 🖥️")
        if excluding != 'smart_ambient' and hasattr(self, 'smart_ambi_btn'):
            self.smart_ambi_btn.config(text="Start Smart Ambient 🎯")

    def on_mode_change(self):
        """Handle light mode change"""
        self.device_manager.set_mode(self.mode_var.get())
        self.effects_engine.stop_all_effects()

    def on_turn_on(self):
        """Turn on the lamp and reset UI"""
        self.device_manager.turn_on()
        self.status_var.set("Turned ON ✅")

    def on_turn_off(self):
        """Stop all effects and turn off the lamp with priority"""
        # Stop all effect generation first
        self.effects_engine.stop_all_effects()
        self._reset_effect_buttons(None)

        # Stop audio if running
        if AUDIO_AVAILABLE and self.audio_processor.mic_running:
            self.audio_processor.stop_listening()
            if hasattr(self, 'mic_btn'):
                self.mic_btn.config(text="Start Music Sync 🎤")

        # Send priority OFF command
        self.device_manager.turn_off()
        self.status_var.set("Turned OFF 🌑")

    def on_close(self):
        """Handle application close"""
        self.logger.info("Closing application...")

        # Stop all effects
        self.effects_engine.cleanup()

        # Stop audio processing
        self.audio_processor.cleanup()
        # Stop API server
        try:
            if hasattr(self, 'api_httpd') and self.api_httpd:
                self.api_httpd.shutdown()
                self.api_httpd.server_close()
        except Exception:
            pass

        # Close device connection
        self.device_manager.close()

        # Save configuration
        self.config.save()

        # Destroy window
        self.root.destroy()

        self.logger.info("Application closed successfully")


def main():
    """Main entry point"""
    # Hold a loopback socket open for the process lifetime as a single-instance lock.
    # Two copies talking to the same lamp at once fight over its connection and
    # commands (e.g. the White Light sliders) silently stop working.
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
    app = LampControllerUI(root)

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
