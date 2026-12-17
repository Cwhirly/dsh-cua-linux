import json
import shutil
import subprocess

from ..errors import NativeFailure
from ..windows import Window
from .wayland import WaylandBackend


class UmbrielBackend(WaylandBackend):
    name = "umbriel"

    def __init__(self, options):
        super().__init__(options)
        self.umbriel = shutil.which("umbriel")

    def _json(self, *args: str):
        if self.umbriel is None:
            raise NativeFailure(
                "MISSING_DEPENDENCY", "The Umbriel compositor command is not on PATH"
            )
        try:
            result = subprocess.run(
                [self.umbriel, *args],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=4,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise NativeFailure(
                "BACKEND_TIMEOUT", "umbriel IPC did not answer within 4s"
            ) from error
        if result.returncode != 0:
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise NativeFailure("BACKEND_FAILED", f"umbriel {' '.join(args)} failed: {detail}")
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError as error:
            raise NativeFailure("BACKEND_FAILED", "umbriel did not return valid JSON") from error

    def _scales(self) -> dict[str, float]:
        outputs = self._json("outputs", "--json")
        scales: dict[str, float] = {}
        for output in outputs:
            if not output.get("enabled"):
                continue
            scales[str(output.get("name"))] = float(output.get("scale") or 1.0)
        return scales

    def list_windows(self):
        scales = self._scales()
        rows = self._json("windows", "--json")
        windows: list[Window] = []
        for row in rows:
            output = row.get("output") or ""
            windows.append(
                Window(
                    id=str(row.get("id", "")),
                    app_id=str(row.get("app_id") or ""),
                    title=str(row.get("title") or ""),
                    pid=row.get("pid")
                    if isinstance(row.get("pid"), int) and row.get("pid") > 0
                    else None,
                    x=float(row.get("x", 0)),
                    y=float(row.get("y", 0)),
                    width=float(row.get("w", 0)),
                    height=float(row.get("h", 0)),
                    scale=scales.get(output, 1.0),
                    output=output or None,
                    focused=bool(row.get("active")),
                    visible=bool(row.get("visible")),
                    minimized=bool(row.get("minimized")),
                    workspace=row.get("workspace"),
                    xwayland=bool(row.get("xwayland")),
                )
            )
        return windows

    def _focus(self, window) -> None:
        self._msg("window-focus", window.id)

    def _restore(self, window) -> None:
        if window.minimized:
            self._msg("window-restore-minimized")
        self._msg("window-focus", window.id)

    def _msg(self, action: str, *args: str) -> None:
        if self.umbriel is None:
            raise NativeFailure(
                "MISSING_DEPENDENCY", "The Umbriel compositor command is not on PATH"
            )
        try:
            result = subprocess.run(
                [self.umbriel, "msg", action, *args],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=4,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise NativeFailure("BACKEND_TIMEOUT", "umbriel did not answer within 4s") from error
        if result.returncode != 0:
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise NativeFailure(
                "FOCUS_FAILED", f"umbriel {action} failed: {detail or 'command failed'}"
            )
