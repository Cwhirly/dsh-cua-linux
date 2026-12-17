import sys
import time

from . import keyboard
from .errors import NativeFailure
from .ops_common import focus, point, selection
from .ops_common import window as resolve_window

METHODS = {
    "mouseMove",
    "toggleMouse",
    "click",
    "drag",
    "scroll",
    "typeText",
    "paste",
    "pressKey",
    "sendKeyEvent",
}


def _window(service, params, selected):
    return resolve_window(service, params, selected)


def _buttons(value):
    button = str(value or "left")
    if button not in {"left", "right", "middle"}:
        raise NativeFailure("INVALID_ARGUMENT", f"Unsupported mouse button {button!r}")
    return button


def _modifier_keys(names) -> list[str]:
    return [keyboard.keysym(name) for name in (names or [])]


def handle(service, method, params):
    if service.input_blocked:
        raise NativeFailure(
            "SYSTEM_INPUT_DISABLED",
            "System mouse and keyboard access is disabled in Computer Use settings; use accessibility actions or ask the user to enable it",
        )
    if method == "mouseMove":
        selected = selection(service, params)
        target, x, y, _element = point(service, params, selected)
        gx, gy = target.global_point(x, y)
        service.backend.input().move(gx, gy)
        return {"dispatched": True, "hoverRoute": "system-pointer", "systemPointerMoved": True}

    if method == "toggleMouse":
        selected = selection(service, params)
        target = _window(service, params, selected)
        button = _buttons(params.get("mouseButton"))
        driver = service.backend.input()
        if str(params.get("direction")) == "down":
            focus(service, target)
            driver.down(button)
            service.hold(
                {
                    "kind": "mouse",
                    "appHandle": str(params.get("appHandle")),
                    "windowId": target.id,
                    "button": button,
                    "mode": "system",
                }
            )
        else:
            driver.up(button)
            service.unhold_mouse(str(params.get("appHandle")), target.id, button)
        return {"dispatched": True}

    if method == "click":
        return _click(service, params)

    if method == "drag":
        return _drag(service, params)

    if method == "scroll":
        selected = selection(service, params)
        target, x, y, _element = point(service, params, selected)
        changed = focus(service, target)
        gx, gy = target.global_point(x, y)
        driver = service.backend.input()
        driver.move(gx, gy)
        driver.scroll(-int(params.get("deltaLinesX") or 0), -int(params.get("deltaLinesY") or 0))
        return {"dispatched": True, "foregroundChanged": changed}

    if method == "typeText":
        selected = selection(service, params)
        target = _window(service, params, selected)
        changed = focus(service, target)
        time.sleep(0.05)
        service.backend.input().type_text(
            str(params.get("text") or ""),
            native_wayland=not target.xwayland,
        )
        return {"dispatched": True, "foregroundChanged": changed}

    if method == "paste":
        return _paste(service, params)

    if method == "pressKey":
        selected = selection(service, params)
        target = _window(service, params, selected)
        changed = focus(service, target)
        chain = keyboard.chord(str(params.get("key") or ""), params.get("modifiers"))
        service.backend.input().key(chain)
        return {"dispatched": True, "foregroundChanged": changed}

    if method == "sendKeyEvent":
        selected = selection(service, params)
        target = _window(service, params, selected)
        changed = focus(service, target)
        driver = service.backend.input()
        key = str(params.get("key") or "")
        sym = keyboard.keysym(key)
        if str(params.get("direction")) == "down":
            driver.key_down(sym)
            record = {
                "kind": "key",
                "appHandle": str(params.get("appHandle")),
                "key": key,
                "mode": "system",
            }
            if params.get("windowId") is not None:
                record["windowId"] = target.id
            service.hold(record)
        else:
            driver.key_up(sym)
            service.unhold_key(str(params.get("appHandle")), key)
        return {"dispatched": True, "foregroundChanged": changed}

    raise NativeFailure("UNKNOWN_METHOD", f"Unsupported input method {method!r}")


def _click(service, params):
    selected = selection(service, params)
    target, x, y, _element = point(service, params, selected)
    changed = focus(service, target)
    driver = service.backend.input()
    button = _buttons(params.get("mouseButton"))
    count = int(params.get("clickCount") or 1)
    hold_ms = max(0, min(5000, int(params.get("holdMs") or 0)))
    gx, gy = target.global_point(x, y)
    modifiers = _modifier_keys(params.get("modifiers"))
    for key in modifiers:
        driver.key_down(key)
    try:
        driver.move(gx, gy)
        driver.click(button, count, hold_ms)
    finally:
        for key in reversed(modifiers):
            driver.key_up(key)
    return {"dispatched": True, "foregroundChanged": changed}


def _drag(service, params):
    selected = selection(service, params)
    target = _window(service, params, selected)
    changed = focus(service, target)
    driver = service.backend.input()
    button = _buttons(params.get("mouseButton"))
    steps = max(2, min(240, int(params.get("steps") or 20)))
    duration = max(1, min(5000, int(params.get("durationMs") or 400)))
    fx, fy = target.global_point(float(params.get("fromX") or 0), float(params.get("fromY") or 0))
    tx, ty = target.global_point(float(params.get("toX") or 0), float(params.get("toY") or 0))
    modifiers = _modifier_keys(params.get("modifiers"))
    for key in modifiers:
        driver.key_down(key)
    try:
        driver.move(fx, fy)
        driver.down(button)
        try:
            for step in range(1, steps + 1):
                driver.move(fx + (tx - fx) * step / steps, fy + (ty - fy) * step / steps)
                time.sleep(duration / steps / 1000)
        finally:
            driver.up(button)
    finally:
        for key in reversed(modifiers):
            driver.key_up(key)
    return {"dispatched": True, "foregroundChanged": changed}


def _paste(service, params):
    selected = selection(service, params)
    target = _window(service, params, selected)
    changed = focus(service, target)
    driver = service.backend.input()
    clipboard = service.backend.clipboard()
    text = str(params.get("text") or "")
    mime = (
        "text/html" if str(params.get("format") or "text") == "html" else "text/plain;charset=utf-8"
    )
    limit = int(params.get("maxClipboardBytes") or 32 * 1024 * 1024)
    timeout = max(0.1, int(params.get("pasteReadTimeoutMs") or 1000) / 1000)
    previous = None
    try:
        previous = clipboard.read(limit, timeout)
    except Exception:
        previous = None
    try:
        clipboard.write(text, mime)
        time.sleep(0.08)
        driver.key("ctrl+v")
        time.sleep(0.12)
    finally:
        try:
            if previous is not None:
                clipboard.write(previous, "text/plain;charset=utf-8")
            else:
                clipboard.clear()
        except Exception as error:
            print(f"[cua-linux] could not restore clipboard: {error}", file=sys.stderr, flush=True)
    return {"dispatched": True, "foregroundChanged": changed}
