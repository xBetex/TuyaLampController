#!/usr/bin/env python3
"""
Smart Lamp Controller - Fast Mode Entry Point

White light, static color, and effects only — skips audio device scanning
so the window opens almost instantly. Use main.py for the full app
(adds music sync and ambilight).
"""

import sys
import os

# Add src directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from simple_lamp_controller import main

if __name__ == "__main__":
    main()
