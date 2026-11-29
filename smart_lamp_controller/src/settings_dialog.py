#!/usr/bin/env python3
"""
Shared "Device Settings" dialog (IP address + local_key), used by all three
lamp controller entry points (full, fast, minimal) so the field layout and
save/validate logic live in exactly one place.
"""

import ipaddress
import tkinter as tk
from tkinter import ttk, messagebox


def open_settings_dialog(controller):
    """Open (or focus, if already open) the device settings dialog.

    `controller` needs: root, config, device_manager, status_var, and
    (optionally) an on_reconnect() method for the "Save + Reconnect" button.
    """
    try:
        if hasattr(controller, 'settings_win') and controller.settings_win.winfo_exists():
            controller.settings_win.lift()
            return
    except Exception:
        pass

    win = tk.Toplevel(controller.root)
    controller.settings_win = win
    win.title("Device Settings")
    win.transient(controller.root)
    win.resizable(False, False)
    win.grab_set()

    frame = ttk.Frame(win, padding="15")
    frame.pack(fill=tk.BOTH, expand=True)

    ttk.Label(frame, text="Device IP Address:").grid(row=0, column=0, sticky=tk.W, pady=(0, 6))
    ip_var = tk.StringVar(value=controller.config.get('device.address', ''))
    ip_entry = ttk.Entry(frame, textvariable=ip_var, width=32)
    ip_entry.grid(row=1, column=0, sticky=tk.W + tk.E)
    ip_entry.focus()

    ttk.Label(frame, text="Local Key:").grid(row=2, column=0, sticky=tk.W, pady=(12, 6))
    key_var = tk.StringVar(value=controller.config.get('device.local_key', ''))
    key_entry = ttk.Entry(frame, textvariable=key_var, width=32, show="*")
    key_entry.grid(row=3, column=0, sticky=tk.W + tk.E)

    show_key_var = tk.BooleanVar(value=False)
    ttk.Checkbutton(
        frame, text="Show key", variable=show_key_var,
        command=lambda: key_entry.config(show="" if show_key_var.get() else "*")
    ).grid(row=4, column=0, sticky=tk.W, pady=(4, 0))

    help_row = 5
    if hasattr(controller, "api_token"):
        ttk.Label(frame, text="Android API Token:").grid(
            row=6, column=0, sticky=tk.W, pady=(12, 6)
        )
        token_var = tk.StringVar(value=controller.api_token)
        token_entry = ttk.Entry(frame, textvariable=token_var, width=32, show="*")
        token_entry.grid(row=7, column=0, sticky=tk.W + tk.E)

        show_token_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            frame, text="Show token", variable=show_token_var,
            command=lambda: token_entry.config(show="" if show_token_var.get() else "*")
        ).grid(row=8, column=0, sticky=tk.W, pady=(4, 0))

        def copy_token():
            win.clipboard_clear()
            win.clipboard_append(token_var.get())
            win.update_idletasks()
            messagebox.showinfo("Copied", "API token copied to clipboard.", parent=win)

        ttk.Button(frame, text="Copy API Token", command=copy_token).grid(
            row=9, column=0, sticky=tk.W, pady=(4, 0)
        )
        help_row = 10

    ttk.Label(
        frame,
        text="Paste a new local_key here if it changed on Tuya's side\n"
             "(e.g. after fetching it again via the Cloud API)."
    ).grid(row=help_row, column=0, sticky=tk.W, pady=(10, 12))

    def save(reconnect):
        ip_value = ip_var.get().strip()
        try:
            ipaddress.ip_address(ip_value)
        except ValueError:
            messagebox.showerror("Invalid IP", "Please enter a valid IPv4 or IPv6 address.")
            return

        key_value = key_var.get().strip()
        if not key_value:
            messagebox.showerror("Invalid Key", "Local key cannot be empty.")
            return

        old_ip = controller.config.get('device.address', '')
        old_key = controller.config.get('device.local_key', '')
        controller.config.set('device.address', ip_value)
        controller.config.set('device.local_key', key_value)
        if not controller.config.save():
            messagebox.showerror("Save Failed", "Unable to save lamp configuration.")
            return

        # Update the live device manager config so a reconnect uses the new values
        controller.device_manager.device_config['address'] = ip_value
        controller.device_manager.device_config['local_key'] = key_value
        controller.status_var.set(f"Saved IP: {ip_value}")
        win.destroy()

        changed = ip_value != old_ip or key_value != old_key
        if reconnect and changed and hasattr(controller, 'on_reconnect'):
            controller.on_reconnect()

    btn_frame = ttk.Frame(frame)
    btn_frame.grid(row=help_row + 1, column=0, sticky=tk.E)
    ttk.Button(btn_frame, text="Cancel", command=win.destroy).pack(side=tk.RIGHT, padx=(0, 8))
    ttk.Button(btn_frame, text="Save", command=lambda: save(False)).pack(side=tk.RIGHT, padx=(0, 8))
    ttk.Button(btn_frame, text="Save + Reconnect", command=lambda: save(True)).pack(side=tk.RIGHT)

    frame.columnconfigure(0, weight=1)
    win.protocol("WM_DELETE_WINDOW", win.destroy)
