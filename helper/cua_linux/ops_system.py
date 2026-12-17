import os

from . import icons
from .errors import NativeFailure

METHODS = {
    "getCapabilities",
    "permissionStatus",
    "requestPermission",
    "openPermissionSettings",
    "applicationIcons",
    "getHeldInputs",
    "releaseHeldInputs",
}

METHOD_LIST = [
    "activate",
    "click",
    "drag",
    "findApps",
    "getActionSchema",
    "getApp",
    "getCapabilities",
    "getState",
    "invoke",
    "launchApp",
    "listActions",
    "listApps",
    "listWindows",
    "mouseMove",
    "paste",
    "performAction",
    "pressKey",
    "screenshot",
    "scroll",
    "selectText",
    "sendKeyEvent",
    "setValue",
    "show",
    "toggleMouse",
    "typeText",
]


def _permissions(service):
    permissions = service.backend.permissions()
    accessibility = bool(permissions.get("accessibility"))
    screen = bool(permissions.get("screenRecording"))
    return accessibility, screen, permissions


def _permission_status(service):
    accessibility, screen, permissions = _permissions(service)
    pid = os.getpid()
    parent = os.getppid()
    try:
        parent_name = os.path.basename(os.readlink(f"/proc/{parent}/exe"))
    except OSError:
        parent_name = "node"
    return {
        "platform": "darwin",
        "accessibility": accessibility,
        "screenRecording": screen,
        "helper": {"pid": pid, "name": "cua-linux", "path": os.path.abspath(__file__)},
        "parent": {"pid": parent, "name": parent_name},
        "launchApplication": {
            "name": f"Linux desktop ({service.backend.describe()})",
            "path": os.path.abspath(__file__),
        },
    }


def handle(service, method, params):
    if method == "getCapabilities":
        accessibility, screen, permissions = _permissions(service)
        return {
            "platform": "linux",
            "permissions": {
                "accessibility": accessibility,
                "screenRecording": screen,
            },
            "appLevelAccessibility": True,
            "systemInput": not service.input_blocked,
            "keyboard": ["app", "window"],
            "sessionLocked": None,
            "methods": METHOD_LIST,
            "coordinateSpace": "screenshot-pixels",
            "browser": False,
        }

    if method in {"permissionStatus", "requestPermission", "openPermissionSettings"}:
        return _permission_status(service)

    if method == "applicationIcons":
        paths = params.get("paths") or []
        return {
            str(path): value for path in paths if (value := icons.resolve(str(path))) is not None
        }

    if method == "getHeldInputs":
        return service.held_records()

    if method == "releaseHeldInputs":
        return service.release_inputs()

    raise NativeFailure("UNKNOWN_METHOD", f"Unsupported system method {method!r}")
