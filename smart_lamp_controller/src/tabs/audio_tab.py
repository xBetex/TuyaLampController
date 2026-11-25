#!/usr/bin/env python3
"""
Audio Tab - Music synchronization controls
"""

import tkinter as tk
from tkinter import ttk, messagebox
import time
from .base_tab import BaseTab

# Check audio availability
try:
    from core.audio_processor import AUDIO_AVAILABLE
except ImportError:
    AUDIO_AVAILABLE = False


class AudioTab(BaseTab):
    """Tab for music sync / audio reactive effects"""

    def get_tab_title(self) -> str:
        return "Music Sync"

    def _build_content(self):
        if not AUDIO_AVAILABLE:
            ttk.Label(
                self.content,
                text="Audio features not available.\n\nInstall pyaudio, numpy, scipy for music sync.",
                font=("Segoe UI", 11),
                foreground="#666666"
            ).pack(expand=True)
            return

        self._setup_audio_mode()
        self._setup_visualization()
        self._setup_device_selection()
        self._setup_sync_controls()

    def _setup_audio_mode(self):
        """Setup audio mode selection"""
        mode_frame = self.create_labeled_frame("Audio Reactive Mode")

        self.audio_mode = tk.StringVar(value="rms_both")

        modes = [
            ("rms_both", "RMS: Volume -> Brightness + Color"),
            ("rms_brightness", "RMS: Volume -> Brightness Only"),
            ("beat_color", "Beat Detection -> Color Changes"),
            ("beat_white_flash", "Beat Detection -> White Flash"),
            ("frequency_bands", "Frequency Bands -> Rainbow")
        ]

        for value, text in modes:
            ttk.Radiobutton(
                mode_frame,
                text=text,
                variable=self.audio_mode,
                value=value
            ).pack(anchor=tk.W, pady=2)

        # Beat sensitivity
        sens_frame = ttk.Frame(mode_frame)
        sens_frame.pack(fill=tk.X, pady=(10, 0))

        ttk.Label(sens_frame, text="Beat Sensitivity:").pack(side=tk.LEFT)

        self.beat_sensitivity = tk.DoubleVar(
            value=self.config.get('audio.default_sensitivity', 2.5)
        )
        ttk.Scale(
            sens_frame,
            from_=0.5,
            to=8.0,
            variable=self.beat_sensitivity,
            orient=tk.HORIZONTAL,
            length=200
        ).pack(side=tk.LEFT, padx=(10, 0))

        # BPM display
        self.bpm_label = ttk.Label(
            mode_frame,
            text="BPM: --",
            font=("Arial", 10, "bold")
        )
        self.bpm_label.pack(anchor=tk.W, pady=(5, 0))

        # Export to controller
        self.controller.audio_mode = self.audio_mode
        self.controller.beat_sensitivity = self.beat_sensitivity
        self.controller.bpm_label = self.bpm_label

        # Apply sensitivity/viz changes live while music mode is running
        try:
            self.beat_sensitivity.trace_add("write", lambda *_: self.on_sensitivity_change())
        except Exception:
            pass

    def _setup_visualization(self):
        """Setup audio visualization"""
        viz_frame = self.create_labeled_frame("Audio Level Visualization")

        self.audio_canvas = tk.Canvas(
            viz_frame,
            height=80,
            bg="black",
            relief="sunken",
            bd=2
        )
        self.audio_canvas.pack(fill=tk.X)

        # Visualization controls
        viz_ctrl = ttk.Frame(viz_frame)
        viz_ctrl.pack(fill=tk.X, pady=(8, 0))

        # Viz mode
        ttk.Label(viz_ctrl, text="Viz:").grid(row=0, column=0, sticky=tk.W)
        self.viz_mode_var = tk.StringVar(value="levels")
        ttk.Radiobutton(
            viz_ctrl, text="Levels", variable=self.viz_mode_var, value="levels"
        ).grid(row=0, column=1, sticky=tk.W)
        ttk.Radiobutton(
            viz_ctrl, text="Reactive Spectrum", variable=self.viz_mode_var, value="spectrum"
        ).grid(row=0, column=2, padx=(6, 12), sticky=tk.W)

        # Viz Gain
        ttk.Label(viz_ctrl, text="Viz Gain:").grid(row=1, column=0, sticky=tk.W)
        self.viz_gain_var = tk.DoubleVar(value=2.0)
        ttk.Scale(
            viz_ctrl, from_=0.5, to=4.0, variable=self.viz_gain_var,
            orient=tk.HORIZONTAL, length=180
        ).grid(row=1, column=1, padx=(6, 12), sticky=tk.W)

        # Bars count
        ttk.Label(viz_ctrl, text="Bars:").grid(row=1, column=2, sticky=tk.W)
        self.viz_bars_var = tk.IntVar(value=40)
        ttk.Scale(
            viz_ctrl, from_=10, to=80, variable=self.viz_bars_var,
            orient=tk.HORIZONTAL, length=180
        ).grid(row=1, column=3, padx=(6, 0), sticky=tk.W)

        # Sensitivity label
        self.sens_label_var = tk.StringVar(value="Medium")
        ttk.Label(viz_frame, textvariable=self.sens_label_var).pack(anchor=tk.W, pady=(6, 0))

        # Export to controller
        self.controller.audio_canvas = self.audio_canvas
        self.controller.viz_mode_var = self.viz_mode_var
        self.controller.viz_gain_var = self.viz_gain_var
        self.controller.viz_bars_var = self.viz_bars_var
        self.controller.sens_label_var = self.sens_label_var

        # Redraw immediately with current levels when viz settings change
        try:
            for var in (self.viz_gain_var, self.viz_bars_var, self.viz_mode_var):
                var.trace_add(
                    "write",
                    lambda *_: self.update_audio_visualization(
                        getattr(self.controller.audio_processor, 'audio_levels', [])
                    )
                )
        except Exception:
            pass

    def _setup_device_selection(self):
        """Setup audio device selection"""
        device_frame = self.create_labeled_frame("Audio Input Device")

        ttk.Label(device_frame, text="Select Input Device:").pack(anchor=tk.W, pady=(0, 5))

        audio_processor = self.controller.audio_processor

        if audio_processor.audio_devices:
            dev_names = [d[1] for d in audio_processor.audio_devices]
            dev_ids = [d[0] for d in audio_processor.audio_devices]

            self.device_combo = ttk.Combobox(
                device_frame, values=dev_names, state="readonly"
            )
            self.device_combo.pack(fill=tk.X, pady=(0, 5))

            # Set default device
            default_idx = audio_processor.get_default_input_device_index()
            try:
                list_pos = next((i for i, v in enumerate(dev_ids) if v == default_idx), 0)
                self.device_combo.current(list_pos)
            except Exception:
                self.device_combo.current(0)

            self.device_combo.bind("<<ComboboxSelected>>", self.on_audio_device_change)

            # Restart button
            ttk.Button(
                device_frame,
                text="Restart Audio Service",
                command=self.restart_audio_service
            ).pack(fill=tk.X)

            self.controller.device_combo = self.device_combo
        else:
            ttk.Label(device_frame, text="No audio devices found").pack()

    def _setup_sync_controls(self):
        """Setup music sync control"""
        sync_frame = self.create_labeled_frame("Music Synchronization")

        ttk.Label(
            sync_frame,
            text="Choose how the lamp reacts to audio input"
        ).pack(pady=(0, 10))

        self.mic_btn = ttk.Button(
            sync_frame,
            text="Start Music Sync",
            command=self.toggle_audio_sync
        )
        self.mic_btn.pack(fill=tk.X)

        # Export to controller
        self.controller.mic_btn = self.mic_btn

    # Event handlers
    def on_audio_device_change(self, event):
        """Handle audio device change"""
        audio_processor = self.controller.audio_processor

        sel_idx = self.device_combo.current()
        if sel_idx >= 0:
            dev_id = audio_processor.audio_devices[sel_idx][0]
            audio_processor.set_device(dev_id)

            if audio_processor.mic_running:
                audio_processor.restart()

    def restart_audio_service(self):
        """User-triggered restart of audio service"""
        if not AUDIO_AVAILABLE:
            messagebox.showerror("Audio Error", "PyAudio not available")
            return
        self.controller.audio_processor.restart()

    def toggle_audio_sync(self):
        """Toggle audio synchronization"""
        if not self.check_connection():
            return

        if not AUDIO_AVAILABLE:
            messagebox.showerror("Audio Error", "PyAudio not available")
            return

        audio_processor = self.controller.audio_processor

        if audio_processor.mic_running:
            audio_processor.stop_listening()
            self.effects_engine.stop_audio_effect()
            self.mic_btn.config(text="Start Music Sync")
        else:
            # Get brightness from color tab
            brightness = 1000
            if hasattr(self.controller, 'color_bright_var'):
                brightness = int(self.controller.color_bright_var.get())

            self.effects_engine.set_audio_parameters(
                mode=self.audio_mode.get(),
                sensitivity=self.beat_sensitivity.get(),
                brightness=brightness
            )

            if audio_processor.start_listening():
                self.effects_engine.start_audio_effect()
                self.mic_btn.config(text="Stop Music Sync")
                self.controller._reset_effect_buttons('music')

    def on_sensitivity_change(self):
        """Apply sensitivity changes live to effects engine while music sync runs"""
        audio_processor = self.controller.audio_processor
        if AUDIO_AVAILABLE and audio_processor.mic_running:
            brightness = 1000
            if hasattr(self.controller, 'color_bright_var'):
                brightness = int(self.controller.color_bright_var.get())
            self.effects_engine.set_audio_parameters(
                mode=self.audio_mode.get(),
                sensitivity=self.beat_sensitivity.get(),
                brightness=brightness
            )

    def update_bpm_display(self, bpm):
        """Update BPM display (called from a background thread)"""
        self.root.after(0, self._update_bpm_display_main_thread, bpm)

    def _update_bpm_display_main_thread(self, bpm):
        """Update BPM display on the main thread"""
        self.bpm_label.config(text=f"BPM: {bpm}")

    def update_audio_visualization(self, levels):
        """Update audio level visualization (called from a background thread)"""
        # Throttle at the source to ~25 FPS to avoid flooding the UI queue
        now = time.monotonic()
        if now - getattr(self, '_last_viz_callback_time', 0) < 0.04:
            return
        self._last_viz_callback_time = now
        self.root.after(0, self._update_audio_visualization_main_thread, levels)

    def _update_audio_visualization_main_thread(self, levels):
        """Draw the audio level bars on the main thread"""
        c = self.audio_canvas
        c.delete("all")
        width = c.winfo_width() or 400
        height = c.winfo_height() or 80

        mode = self.viz_mode_var.get()
        if mode == 'spectrum':
            src = getattr(self.controller.audio_processor, 'viz_spectrum', [])
        else:
            src = levels

        src_len = len(src)
        if src_len == 0:
            return

        try:
            desired_bars = max(10, min(80, int(self.viz_bars_var.get())))
        except Exception:
            desired_bars = src_len

        # Resample levels to desired bar count via linear interpolation
        if desired_bars != src_len and desired_bars > 1 and src_len > 1:
            resampled = []
            for i in range(desired_bars):
                pos = i * (src_len - 1) / (desired_bars - 1)
                j = int(pos)
                frac = pos - j
                if j + 1 < src_len:
                    val = src[j] * (1 - frac) + src[j + 1] * frac
                else:
                    val = src[j]
                resampled.append(val)
            src = resampled
        num_bars = len(src)
        bar_width = width / num_bars

        try:
            vis_gain = float(self.viz_gain_var.get())
        except Exception:
            vis_gain = 2.0

        # Per-bar peak hold with decay
        if not hasattr(self, '_bar_peaks') or len(self._bar_peaks) != num_bars:
            self._bar_peaks = [0.0] * num_bars

        decay = 0.04
        min_visible = 2
        for i, level in enumerate(src):
            lvl = min(1.0, max(0.0, float(level) * vis_gain))
            x1, x2 = i * bar_width, (i + 1) * bar_width - 2
            bar_height = max(min_visible, int(lvl * height)) if lvl > 0 else 0
            y1, y2 = height - bar_height, height

            color = "#ff0000" if lvl > 0.7 else "#ffff00" if lvl > 0.4 else "#00ff00"
            if bar_height > 0:
                c.create_rectangle(x1, y1, x2, y2, fill=color, outline="")

            self._bar_peaks[i] = max(self._bar_peaks[i] - decay, lvl)
            peak_y = int(height - self._bar_peaks[i] * height)
            if 0 <= peak_y < height:
                c.create_rectangle(x1, peak_y, x2, peak_y + 2, fill="#ff66aa", outline="")

        try:
            s = float(self.beat_sensitivity.get())
        except Exception:
            s = 2.5
        label = "Low" if s < 2 else "Medium" if s < 4.5 else "High" if s < 6.5 else "Extreme"
        self.sens_label_var.set(f"Sensitivity: {label}")
