import shutil
import subprocess

from ..availability import atspi_available
from ..clipboard import WaylandClipboard
from ..errors import NativeFailure
from ..input import WlrootsInput
from ..png import dimensions
from .base import Backend


class WaylandBackend(Backend):
    """Shared Wayland behavior: wdotool input and grim region capture."""

    def __init__(self, options):
        self.options = options
        self._input = None
        self._clipboard = None
        self.grim = options.grim_path or "grim"

    def input(self):
        if self._input is None:
            self._input = WlrootsInput(self.options.wdotool_path, self.options.type_delay_ms)
        return self._input

    def clipboard(self):
        if self._clipboard is None:
            self._clipboard = WaylandClipboard()
        return self._clipboard

    def capture(self, window) -> tuple[bytes, int, int]:
        binary = shutil.which(self.grim) or self.grim
        try:
            result = subprocess.run(
                [binary, "-g", window.region, "-"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=8,
                check=False,
            )
        except FileNotFoundError as error:
            raise NativeFailure(
                "MISSING_DEPENDENCY", "grim is required for window capture"
            ) from error
        except subprocess.TimeoutExpired as error:
            raise NativeFailure("CAPTURE_TIMEOUT", "grim did not finish within 8s") from error
        if result.returncode != 0 or not result.stdout:
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise NativeFailure(
                "CAPTURE_FAILED", f"grim could not capture the window: {detail or 'no image'}"
            )
        width, height = dimensions(result.stdout)
        return result.stdout, width, height

    def permissions(self) -> dict:
        return {
            "accessibility": atspi_available(),
            "screenRecording": bool(shutil.which(self.grim)),
            "input": bool(shutil.which(self.options.wdotool_path or "wdotool")),
            "sessionLocked": False,
        }
