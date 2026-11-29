# Tuya Lamp Controller

Python application for controlling Tuya-based RGB smart lamps over the local network. Features a tkinter GUI, real-time screen color capture (ambilight), visual effects, music synchronization, and a REST API for external control. Includes a companion Android app.

![Screen Color Analyzer](assets/screen_color_analyzer.png)

## Features

- **Device Control** — Power, brightness, color temperature via Tuya protocol v3.5
- **RGB Color Picker** — Full color selection with live preview
- **Ambilight / Screen Capture** — Mirrors dominant screen colors to the lamp in real-time with adaptive smoothing
- **Visual Effects** — Rainbow, strobe, blinker with adjustable speed
- **Music Sync** — Audio-reactive lighting (RMS, beat detection, frequency bands)
- **REST API** — HTTP server on port 8765 for external control (no dependencies beyond stdlib)
- **Android App** — Kotlin/Jetpack Compose companion app via Retrofit

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Interactive launcher (menu: run the app, tune ambilight, pair a device, tests, build...)
run.bat

# Or run directly
python smart_lamp_controller/main.py          # Main GUI (all features)
python smart_lamp_controller/main_fast.py     # Fast mode — white/color/effects, no audio/ambilight
python smart_lamp_controller/main_tray.py     # Tray / Taskbar resident mode (0% CPU background)
python smart_lamp_controller/main_minimal.py  # Minimal mode — power + white + color only
python screen_color_analyzer.py               # Screen color analyzer (ambilight tuning)
start_tray.vbs                                # Launch tray mode 100% silently (no console window)
setup_startup.bat                             # Configure auto-start with Windows & desktop shortcut
```

Only one instance (main, fast, or minimal mode) can run at a time — they lock against each other so they don't fight over control of the lamp.

### First-time setup

1. Get your device's **ID**, **IP address**, and **local key** from the Tuya app or cloud API
2. Run `python smart_lamp_controller/scripts/pair_lamp.py` to pair (device must be in pairing mode), or
   `python smart_lamp_controller/scripts/get_local_key.py` to fetch it via Tuya Cloud API (needs an
   approved IoT Core project — see `tinytuya.json` credentials), or create `lamp_config.json` manually:

```json
{
  "device": {
    "name": "My Lamp",
    "id": "your_device_id",
    "address": "192.168.1.100",
    "local_key": "your_local_key",
    "version": "3.5"
  }
}
```

If the local_key ever changes, you don't need to re-edit the file by hand — every mode has a
**Settings** button (IP + local_key, with a show/hide toggle) that updates and reconnects in place.

## Project Structure

```
├── run.bat                         # Single launcher — menu for every command below
├── screen_color_analyzer.py        # Standalone ambilight tuning tool (screenshot above)
├── smart_lamp_controller/          # Main organized package
│   ├── main.py                     #   Entry point (full app)
│   ├── main_fast.py                #   Fast entry point — white/color/effects, no audio/ambilight
│   ├── main_minimal.py             #   Minimal entry point — power + white + color only
│   ├── core/
│   │   ├── device_manager.py       #   Thread-safe Tuya communication (command queue + conflation)
│   │   ├── effects_engine.py       #   Effect lifecycle management
│   │   ├── effects/                #   Rainbow, strobe, blinker (BaseEffect template pattern)
│   │   ├── ambilight_processor.py  #   Screen capture with color change detection
│   │   ├── smart_ambient_processor.py  #   Intelligent color scoring
│   │   └── audio_processor.py      #   RMS, beat detection, frequency analysis
│   ├── src/
│   │   ├── improved_lamp_controller.py  #   Main tkinter GUI (full app)
│   │   ├── simple_lamp_controller.py    #   Fast-mode GUI (white/color/effects only)
│   │   ├── minimal_lamp_controller.py   #   Minimal-mode GUI (power/white/color only)
│   │   ├── settings_dialog.py      #   Shared IP + local_key dialog (all 3 entry points)
│   │   ├── tabs/                   #   Modular UI tabs (color, effects, audio, ambilight)
│   │   └── api_server.py           #   REST API (stdlib http.server)
│   └── utils/
│       └── config.py               #   JSON config with dot-notation access
├── SmartLampApp/                   # Android companion app (Kotlin/Jetpack Compose)
└── requirements.txt
```

## Dependencies

| Package | Required | Purpose |
|---------|----------|---------|
| `tinytuya` | Yes | Tuya device communication |
| `numpy` | For ambilight/audio | Array processing |
| `Pillow` | For ambilight | Image processing |
| `mss` | For ambilight | Screen capture |
| `opencv-python` | Optional | Faster color processing |
| `pyaudio` | For music sync | Audio input |
| `scipy` | For music sync | Frequency analysis |

The app degrades gracefully — audio and ambilight features are simply disabled when their dependencies are missing.

## REST API

Runs on port **8765** and requires an `Authorization: Bearer <token>` header for all GET and POST requests. On first launch the controller generates a strong token and saves it in `smart_lamp_controller/lamp_config.json`. Open Device Settings in the desktop app and use **Copy API Token** to enter it in the Android app.

Keep the API on a trusted local network. Do not expose port 8765 to the internet or configure router port forwarding. For phone-only access, restrict the Windows Firewall rule to the phone's reserved Wi-Fi IP address.

| Method | Endpoint | Body |
|--------|----------|------|
| `GET` | `/status` | — |
| `POST` | `/power` | `{"state": "on"}` |
| `POST` | `/color` | `{"r": 255, "g": 0, "b": 128}` |
| `POST` | `/brightness` | `{"value": 500}` |
| `POST` | `/effect` | `{"name": "rainbow", "speed": 50}` |

## Android App

The `SmartLampApp/` directory contains a Kotlin/Jetpack Compose app that talks to the REST API. See [`SmartLampApp/README.md`](SmartLampApp/README.md) for build instructions.

## Running Tests

```bash
pytest smart_lamp_controller/tests/ -v
```

## License

This project is provided as-is for personal and educational use.
