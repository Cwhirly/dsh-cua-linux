import shutil
import subprocess
import time
from pathlib import Path

from .errors import NativeFailure
from .keyboard import keysym

BUTTONS = {"left": "1", "middle": "2", "right": "3"}
SCROLL_BUTTONS = {"up": "4", "down": "5", "left": "6", "right": "7"}


def _binary(configured: str | None, fallback: str, label: str) -> str:
    candidate = configured or fallback
    found = shutil.which(candidate)
    if found:
        return found
    if Path(candidate).is_file():
        return candidate
    raise NativeFailure("MISSING_DEPENDENCY", f"{label} is required but was not found: {candidate}")


class _Driver:
    def __init__(self, binary: str, prefix: tuple[str, ...], type_delay_ms: int):
        self.binary = binary
        self.prefix = prefix
        self.type_delay_ms = type_delay_ms

    def run(self, *args: str, input_text: str | None = None, timeout: float = 15.0) -> None:
        try:
            result = subprocess.run(
                [self.binary, *self.prefix, *args],
                input=input_text.encode() if input_text is not None else None,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise NativeFailure(
                "INPUT_TIMEOUT", f"{Path(self.binary).name} exceeded {timeout:.0f}s"
            ) from error
        if result.returncode != 0:
            detail = result.stderr.decode("utf-8", "replace").strip().splitlines()
            raise NativeFailure(
                "INPUT_FAILED",
                f"{Path(self.binary).name} failed: {detail[-1] if detail else result.returncode}",
            )

    def move(self, x: float, y: float) -> None:
        self.run("mousemove", str(round(x)), str(round(y)))

    def down(self, button: str) -> None:
        self.run("mousedown", BUTTONS[button])

    def up(self, button: str) -> None:
        self.run("mouseup", BUTTONS[button])

    def click(self, button: str, count: int, hold_ms: int) -> None:
        if hold_ms > 0:
            for _ in range(count):
                self.down(button)
                if hold_ms:
                    time.sleep(hold_ms / 1000)
                self.up(button)
            return
        for _ in range(count):
            self.run("click", BUTTONS[button])

    def scroll(self, dx: int, dy: int) -> None:
        self.run("scroll", str(dx), str(dy))

    def key(self, value: str) -> None:
        self.run("key", value)

    def key_down(self, value: str) -> None:
        self.run("keydown", value)

    def key_up(self, value: str) -> None:
        self.run("keyup", value)

    def type_text(self, text: str, native_wayland: bool = False) -> None:
        raise NotImplementedError

    def close(self) -> None:
        pass


class WlrootsInput(_Driver):
    def __init__(self, wdotool: str | None, type_delay_ms: int):
        super().__init__(
            _binary(wdotool, "wdotool", "wdotool"),
            ("--backend", "wlr-protocols"),
            type_delay_ms,
        )

    def type_text(self, text: str, native_wayland: bool = False) -> None:
        if not text:
            return
        if text.isascii() and not native_wayland:
            for char in text:
                self.key(keysym(char))
                if self.type_delay_ms > 0:
                    time.sleep(self.type_delay_ms / 1000)
            return
        self.run(
            "type",
            "--delay",
            str(self.type_delay_ms),
            "--file",
            "-",
            input_text=text,
            timeout=max(15.0, len(text) / 20),
        )


class X11Input(_Driver):
    def __init__(self, xdotool: str | None, type_delay_ms: int):
        super().__init__(
            _binary(xdotool, "xdotool", "xdotool"),
            (),
            type_delay_ms,
        )

    def scroll(self, dx: int, dy: int) -> None:
        for direction, amount in (
            ("up", max(0, -dy)),
            ("down", max(0, dy)),
            ("left", max(0, -dx)),
            ("right", max(0, dx)),
        ):
            for _ in range(amount):
                self.run("click", SCROLL_BUTTONS[direction])

    def click(self, button: str, count: int, hold_ms: int) -> None:
        if hold_ms > 0:
            super().click(button, count, hold_ms)
            return
        self.run("click", "--repeat", str(count), "--delay", "60", BUTTONS[button])

    def type_text(self, text: str, native_wayland: bool = False) -> None:
        if not text:
            return
        self.run(
            "type",
            "--clearmodifiers",
            "--delay",
            str(self.type_delay_ms),
            "--",
            text,
            timeout=max(15.0, len(text) / 20),
        )
