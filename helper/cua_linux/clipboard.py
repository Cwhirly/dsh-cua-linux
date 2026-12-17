import shutil
import subprocess
from pathlib import Path

from .errors import NativeFailure

TEXT = "text/plain;charset=utf-8"
HTML = "text/html"


def _run(
    argv: list[str],
    data: bytes | None = None,
    timeout: float = 2.0,
    quiet: bool = False,
) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            argv,
            input=data,
            stdout=subprocess.DEVNULL if quiet else subprocess.PIPE,
            stderr=subprocess.DEVNULL if quiet else subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as error:
        raise NativeFailure(
            "MISSING_DEPENDENCY", f"{Path(argv[0]).name} is required but was not found"
        ) from error
    except subprocess.TimeoutExpired as error:
        raise NativeFailure(
            "CLIPBOARD_TIMEOUT", f"{Path(argv[0]).name} exceeded {timeout:.0f}s"
        ) from error


class WaylandClipboard:
    def __init__(self):
        self.copy = shutil.which("wl-copy") or "wl-copy"
        self.paste = shutil.which("wl-paste") or "wl-paste"

    def read(self, max_bytes: int, timeout: float = 1.0) -> str | None:
        result = _run([self.paste, "--no-newline"], timeout=timeout)
        if result.returncode != 0:
            return None
        if len(result.stdout) > max_bytes:
            raise NativeFailure("CLIPBOARD_LIMIT", f"Clipboard contents exceed {max_bytes} bytes")
        return result.stdout.decode("utf-8", "replace")

    def write(self, text: str, mime: str = TEXT, timeout: float = 2.0) -> None:
        result = _run([self.copy, "--type", mime], text.encode(), timeout=timeout, quiet=True)
        if result.returncode != 0:
            raise NativeFailure("CLIPBOARD_FAILED", "Could not write the clipboard")

    def clear(self) -> None:
        _run([self.copy, "--clear"], timeout=1.0, quiet=True)


class X11Clipboard:
    def __init__(self):
        self.xclip = shutil.which("xclip") or "xclip"

    def read(self, max_bytes: int, timeout: float = 1.0) -> str | None:
        result = _run([self.xclip, "-selection", "clipboard", "-o"], timeout=timeout)
        if result.returncode != 0:
            return None
        if len(result.stdout) > max_bytes:
            raise NativeFailure("CLIPBOARD_LIMIT", f"Clipboard contents exceed {max_bytes} bytes")
        return result.stdout.decode("utf-8", "replace")

    def write(self, text: str, mime: str = TEXT, timeout: float = 2.0) -> None:
        result = _run(
            [self.xclip, "-selection", "clipboard", "-i", "-t", mime],
            text.encode(),
            timeout=timeout,
            quiet=True,
        )
        if result.returncode != 0:
            raise NativeFailure("CLIPBOARD_FAILED", "Could not write the clipboard")

    def clear(self) -> None:
        result = _run(
            [self.xclip, "-selection", "clipboard", "-i"], data=b"", timeout=1.0, quiet=True
        )
        if result.returncode != 0:
            return
