"""
Tabs package - UI tab components for Smart Lamp Controller

Tab classes are imported lazily (PEP 562 module __getattr__): a consumer
that only does `from tabs import WhiteLightTab, ColorTab, EffectsTab` never
imports ambilight_tab.py (numpy/opencv/mss) or audio_tab.py (pyaudio) at
all, since those imports only happen if that specific name is actually
accessed.
"""
import importlib

_LAZY_ATTRS = {
    'BaseTab': ('base_tab', 'BaseTab'),
    'WhiteLightTab': ('white_light_tab', 'WhiteLightTab'),
    'ColorTab': ('color_tab', 'ColorTab'),
    'EffectsTab': ('effects_tab', 'EffectsTab'),
    'AmbilightTab': ('ambilight_tab', 'AmbilightTab'),
    'AudioTab': ('audio_tab', 'AudioTab'),
}

__all__ = list(_LAZY_ATTRS.keys()) + ['AUDIO_TAB_AVAILABLE']


def __getattr__(name):
    if name == 'AUDIO_TAB_AVAILABLE':
        try:
            importlib.import_module('.audio_tab', __name__)
            value = True
        except ImportError:
            value = False
        globals()[name] = value
        return value

    if name in _LAZY_ATTRS:
        module_name, attr_name = _LAZY_ATTRS[name]
        try:
            module = importlib.import_module('.' + module_name, __name__)
            value = getattr(module, attr_name)
        except ImportError:
            value = None
        globals()[name] = value
        return value

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
