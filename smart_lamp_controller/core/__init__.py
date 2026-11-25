"""
Core package - Core functionality for Smart Lamp Controller

Deliberately does not re-export submodules here. Import what you need
directly (e.g. `from core.device_manager import DeviceManager`) — anything
imported in this file runs for every consumer of the package, including
fast/minimal modes that never touch ambilight or smart-ambient, and those
modules pull in numpy/opencv/mss/PIL at their own top level.
"""
