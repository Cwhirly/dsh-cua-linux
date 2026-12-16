import os

from ..errors import NativeFailure
from .hyprland import HyprlandBackend
from .umbriel import UmbrielBackend
from .sway import SwayBackend
from .wayland import WaylandBackend


def _detect(env) -> str:
    desktop = (env.get("XDG_CURRENT_DESKTOP") or "").lower()
    if env.get("UMBRIEL_SOCKET") or "umbriel" in desktop.split(":"):
        return "umbriel"
    if env.get("SWAYSOCK"):
        return "sway"
    if env.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return "hyprland"
    if env.get("NIRI_SOCKET"):
        return "niri"
    if env.get("XDG_SESSION_TYPE") == "x11" or env.get("DISPLAY"):
        return "x11"
    raise NativeFailure(
        "UNSUPPORTED_SESSION",
        "No supported Linux desktop session was found. Set backend to umbriel, sway, hyprland, niri or x11.",
    )


def create_backend(name: str, options, env=None):
    env = env or os.environ
    selected = name if name != "auto" else _detect(env)
    if selected == "umbriel":
        return UmbrielBackend(options)
    if selected == "sway":
        return SwayBackend(options)
    if selected == "hyprland":
        return HyprlandBackend(options)
    if selected == "x11":
        from .x11 import X11Backend
        return X11Backend(options)
    if selected == "niri":
        from .niri import NiriBackend
        return NiriBackend(options)
    raise NativeFailure("UNSUPPORTED_BACKEND", f"Unknown Linux CUA backend {selected!r}")
