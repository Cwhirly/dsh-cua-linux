import json
import shutil
import subprocess

from ..errors import NativeFailure
from ..windows import Window
from .wayland import WaylandBackend


class NiriBackend(WaylandBackend):
    name = "niri"

    def __init__(self, options):
        super().__init__(options)
        self.niri = shutil.which("niri")

    def _command(self, argv: list[str], timeout: float = 4.0):
        try:
            result = subprocess.run(
                argv,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout,
                check=False,
            )
        except FileNotFoundError as error:
            raise NativeFailure("MISSING_DEPENDENCY", f"{argv[0]} is not on PATH") from error
        except subprocess.TimeoutExpired as error:
            raise NativeFailure(
                "BACKEND_TIMEOUT", f"{argv[0]} did not answer within {timeout:.0f}s"
            ) from error
        if result.returncode != 0:
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise NativeFailure("BACKEND_FAILED", f"{argv[0]} failed: {detail}")
        return result.stdout

    def _json(self, *args: str):
        if self.niri is None:
            raise NativeFailure("MISSING_DEPENDENCY", "niri is not on PATH")
        try:
            return json.loads(self._command([self.niri, "msg", "--json", *args]))
        except json.JSONDecodeError as error:
            raise NativeFailure("BACKEND_FAILED", "niri did not return valid JSON") from error

    def _outputs(self):
        wdotool = shutil.which(self.options.wdotool_path or "wdotool")
        if not wdotool:
            return []
        try:
            data = self._command([wdotool, "--backend", "wlr-protocols", "outputs", "--json"])
            outputs = json.loads(data)
        except Exception:
            return []
        return outputs if isinstance(outputs, list) else []

    def list_windows(self):
        listed = self._json("windows")
        geometries = {item.get("id"): item for item in self._json("window-geometries") or []}
        outputs = self._outputs()
        windows = []
        for item in listed or []:
            geometry = geometries.get(item.get("id"))
            if not geometry:
                continue
            x, y = float(geometry.get("x", 0)), float(geometry.get("y", 0))
            width, height = (
                max(1.0, float(geometry.get("width", 1))),
                max(1.0, float(geometry.get("height", 1))),
            )
            center = (x + width / 2, y + height / 2)
            containing = next(
                (
                    output
                    for output in outputs
                    if float(output.get("x", 0))
                    <= center[0]
                    < float(output.get("x", 0)) + float(output.get("width", 0))
                    and float(output.get("y", 0))
                    <= center[1]
                    < float(output.get("y", 0)) + float(output.get("height", 0))
                ),
                None,
            )
            scale = float(containing.get("scale") or 1.0) if containing else 1.0
            windows.append(
                Window(
                    id=str(item.get("id")),
                    app_id=str(item.get("app_id") or ""),
                    title=str(item.get("title") or ""),
                    pid=item.get("pid")
                    if isinstance(item.get("pid"), int) and item.get("pid") > 0
                    else None,
                    x=x,
                    y=y,
                    width=width,
                    height=height,
                    scale=scale,
                    output=str(containing.get("name")) if containing else None,
                    focused=bool(item.get("is_focused")),
                    visible=containing is not None,
                    workspace=str(item.get("workspace_id"))
                    if item.get("workspace_id") is not None
                    else None,
                )
            )
        return windows

    def _focus(self, window) -> None:
        if self.niri is None:
            raise NativeFailure("MISSING_DEPENDENCY", "niri is not on PATH")
        self._command([self.niri, "msg", "action", "focus-window", "--id", window.id])
