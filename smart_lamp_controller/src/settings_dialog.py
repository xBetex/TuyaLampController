#!/usr/bin/env python3
"""
Shared "Device Settings" dialog (IP address + local_key), used by all three
lamp controller entry points (full, fast, minimal) so the field layout and
save/validate logic live in exactly one place.
"""

import ipaddress
import json
import socket
import tkinter as tk
from tkinter import ttk, messagebox


def _private_ip_rank(ip: str) -> int:
    """Lower is more likely to be the home/office LAN (vs. a VPN tunnel)."""
    if ip.startswith("192.168."):
        return 0
    parts = ip.split(".")
    if ip.startswith("172.") and len(parts) == 4 and parts[1].isdigit() and 16 <= int(parts[1]) <= 31:
        return 1
    if ip.startswith("10."):
        return 2
    return 3


def _get_lan_ip() -> str:
    """Best-effort guess at this machine's LAN IP (the one the phone can reach).

    Prefers an address in a private LAN range over whatever interface
    currently owns the default route: a VPN client (NordVPN, Tailscale, a
    corporate VPN, etc.) commonly grabs the default route with its own
    tunnel address, which the phone can't reach.
    """
    try:
        candidates = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        candidates = []

    private = [ip for ip in candidates if _private_ip_rank(ip) < 3]
    if private:
        return min(private, key=_private_ip_rank)

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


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

        def show_qr_code():
            try:
                import qrcode
                from PIL import ImageTk
            except ImportError:
                messagebox.showerror(
                    "Missing dependency",
                    "QR pairing needs the 'qrcode' and 'Pillow' packages.\n"
                    "Install with: pip install qrcode[pil]",
                    parent=win,
                )
                return

            base_url = f"http://{_get_lan_ip()}:8765"
            payload = json.dumps({"url": base_url, "token": token_var.get()})
            image = qrcode.make(payload).resize((300, 300))

            qr_win = tk.Toplevel(win)
            qr_win.title("Scan with Android App")
            qr_win.transient(win)
            qr_win.resizable(False, False)

            # Tying the image to qr_win (instead of the implicit default root)
            # and keeping the reference before building the Label guards
            # against a rare Tcl race ("image ... doesn't exist") that can
            # happen if something else in the app touches a Tk image at the
            # same moment; retrying once is enough to recover from it.
            qr_label = None
            for attempt in range(2):
                try:
                    photo = ImageTk.PhotoImage(image, master=qr_win)
                    qr_win.photo = photo  # keep a reference so it isn't garbage-collected
                    qr_label = ttk.Label(qr_win, image=photo)
                    break
                except tk.TclError:
                    if attempt == 1:
                        qr_win.destroy()
                        messagebox.showerror(
                            "QR Code Error",
                            "Could not render the QR code image. Please try again.",
                            parent=win,
                        )
                        return
            qr_label.pack(padx=20, pady=(20, 10))

            ttk.Label(qr_win, text=base_url, font=("Consolas", 9)).pack(pady=(0, 4))
            ttk.Label(
                qr_win,
                text="Open the app, tap Scan QR Code on the Connect screen,\n"
                     "and point the camera at this code.",
                justify=tk.CENTER,
            ).pack(pady=(0, 12))
            ttk.Button(qr_win, text="Close", command=qr_win.destroy).pack(pady=(0, 12))

        token_btn_frame = ttk.Frame(frame)
        token_btn_frame.grid(row=9, column=0, sticky=tk.W, pady=(4, 0))
        ttk.Button(token_btn_frame, text="Copy API Token", command=copy_token).pack(
            side=tk.LEFT
        )
        ttk.Button(token_btn_frame, text="Show QR Code", command=show_qr_code).pack(
            side=tk.LEFT, padx=(8, 0)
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
