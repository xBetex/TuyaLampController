#!/usr/bin/env python3
"""
Smart Lamp Controller - System Tray & Taskbar Background Mode

Starts the fast controller minimized directly into the Windows system tray.
Consumes minimal system resources (0% CPU, low RAM) while keeping the
connection ready for instant one-click control, tray menu adjustments,
global hotkey (Ctrl+Alt+L), and instant window popping.
"""

import sys
import os

# Add src directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from simple_lamp_controller import main

if __name__ == "__main__":
    main(start_minimized=True)
