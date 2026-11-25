#!/usr/bin/env python3
"""
Smart Lamp Controller - Minimal Mode Entry Point

Power, white light, and static color only — no effects, no music sync,
no ambilight. Use main_fast.py to add effects, or main.py for everything.
"""

import sys
import os

# Add src directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from minimal_lamp_controller import main

if __name__ == "__main__":
    main()
