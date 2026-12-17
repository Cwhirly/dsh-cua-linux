import shutil
import subprocess

from ..availability import atspi_available
from ..clipboard import X11Clipboard
from ..errors import NativeFailure
from ..input import X11Input
from ..png import dimensions
from ..windows import Window
from .base import Backend


class X11Backend(Backend):
    name = "x11"

    def __init__(self, options):
        self.options = options
        self.wmctrl = shutil.which("wmctrl")
        self.import_binary = shutil.which(options.import_path or "import")
        self.xdotool = shutil.which(options.xdotool_path or "xdotool")
        self._input = None
        self._clipboard = None

    def _command(self, argv: list[str], timeout: float = 4.0) -> bytes:
        try:
            result = subprocess.run(
                argv,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout,
                check=False,
            )
        except FileNotFoundError as error:
            raise NativeFailure("MISSING_DEPENDENCY", f"{argv[0]} is not installed") from error
        except subprocess.TimeoutExpired as error:
            raise NativeFailure(
                "BACKEND_TIMEOUT", f"{argv[0]} did not answer within {timeout:.0f}s"
            ) from error
        if result.returncode != 0:
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise NativeFailure("BACKEND_FAILED", f"{argv[0]} failed: {detail or 'command failed'}")
        return result.stdout

    def _active_id(self) -> str | None:
        if not self.xdotool:
            return None
        try:
            result = subprocess.run(
                [self.xdotool, "getactivewindow"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=2,
                check=False,
            )
        except Exception:
            return None
        if result.returncode != 0:
            return None
        try:
            return f"0x{int(result.stdout.decode().strip()):x}"
        except ValueError:
            return None

    def _window_class(self, window_id: str) -> str | None:
        if not self.xdotool:
            return None
        try:
            result = subprocess.run(
                [self.xdotool, "getwindowclassname", window_id],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=2,
                check=False,
            )
        except Exception:
            return None
        if result.returncode != 0:
            return None
        value = result.stdout.decode("utf-8", "replace").strip()
        return value or None

    def list_windows(self):
        if not self.wmctrl:
            raise NativeFailure("MISSING_DEPENDENCY", "wmctrl is required for the X11 backend")
        active = self._active_id()
        output = self._command([self.wmctrl, "-lGpx"])
        windows: list[Window] = []
        for line in output.decode("utf-8", "replace").splitlines():
            columns = line.split(None, 9)
            if len(columns) < 10:
                continue
            raw_id, _desktop, pid, x, y, width, height, wm_class, _host, title = columns
            try:
                window_id = f"0x{int(raw_id, 16):x}"
                pid_value = int(pid)
                x_value, y_value, width_value, height_value = (
                    int(x),
                    int(y),
                    int(width),
                    int(height),
                )
            except ValueError:
                continue
            app_id = wm_class.rsplit(".", 1)[-1]
            if wm_class.count(".") > 1:
                app_id = self._window_class(window_id) or app_id
            windows.append(
                Window(
                    id=window_id,
                    app_id=app_id,
                    title=title,
                    pid=pid_value if pid_value > 0 else None,
                    x=float(x_value),
                    y=float(y_value),
                    width=float(max(1, width_value)),
                    height=float(max(1, height_value)),
                    scale=1.0,
                    focused=active == window_id,
                    visible=True,
                )
            )
        return windows

    def _focus(self, window) -> None:
        if not self.wmctrl:
            raise NativeFailure("MISSING_DEPENDENCY", "wmctrl is required for the X11 backend")
        self._command([self.wmctrl, "-ia", window.id])

    def capture(self, window):
        if not self.import_binary:
            raise NativeFailure(
                "MISSING_DEPENDENCY", "ImageMagick import is required for X11 capture"
            )
        try:
            result = subprocess.run(
                [self.import_binary, "-window", window.id, "png:-"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=8,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise NativeFailure("CAPTURE_TIMEOUT", "import did not finish within 8s") from error
        if result.returncode != 0 or not result.stdout:
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise NativeFailure(
                "CAPTURE_FAILED", f"Could not capture the X11 window: {detail or 'no image'}"
            )
        width, height = dimensions(result.stdout)
        return result.stdout, width, height

    def input(self):
        if self._input is None:
            self._input = X11Input(self.options.xdotool_path, self.options.type_delay_ms)
        return self._input

    def clipboard(self):
        if self._clipboard is None:
            self._clipboard = X11Clipboard()
        return self._clipboard

    def permissions(self) -> dict:
        return {
            "accessibility": atspi_available(),
            "screenRecording": bool(self.import_binary),
            "input": bool(shutil.which(self.options.xdotool_path or "xdotool")),
            "sessionLocked": False,
        }
