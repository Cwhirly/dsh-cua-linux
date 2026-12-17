import json
import shutil
import subprocess

from ..errors import NativeFailure
from ..windows import Window
from .wayland import WaylandBackend


class SwayBackend(WaylandBackend):
    name = "sway"

    def __init__(self, options):
        super().__init__(options)
        self.swaymsg = shutil.which("swaymsg")

    def _json(self, kind: str):
        if self.swaymsg is None:
            raise NativeFailure("MISSING_DEPENDENCY", "swaymsg is not on PATH")
        try:
            result = subprocess.run(
                [self.swaymsg, "-t", kind, "-r"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=4,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise NativeFailure("BACKEND_TIMEOUT", "swaymsg did not answer within 4s") from error
        if result.returncode != 0:
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise NativeFailure("BACKEND_FAILED", f"swaymsg {kind} failed: {detail}")
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError as error:
            raise NativeFailure("BACKEND_FAILED", "swaymsg did not return valid JSON") from error

    def _scales(self) -> dict[str, float]:
        result = {}
        for output in self._json("get_outputs"):
            result[str(output.get("name"))] = float(output.get("scale") or 1.0)
        return result

    def _walk(self, node, scales, windows, workspace=None, output=None):
        kind = node.get("type")
        if kind == "workspace":
            workspace = node.get("name")
        current_output = node.get("output") or output
        if kind == "output":
            current_output = node.get("name") or current_output
        if node.get("window") is not None or node.get("app_id"):
            rect = node.get("rect") or {}
            props = node.get("window_properties") or {}
            app_id = node.get("app_id") or props.get("class") or ""
            windows.append(
                Window(
                    id=str(node.get("id")),
                    app_id=str(app_id),
                    title=str(node.get("name") or ""),
                    pid=node.get("pid")
                    if isinstance(node.get("pid"), int) and node.get("pid") > 0
                    else None,
                    x=float(rect.get("x", 0)),
                    y=float(rect.get("y", 0)),
                    width=float(rect.get("width", 0)),
                    height=float(rect.get("height", 0)),
                    scale=scales.get(output, 1.0),
                    output=current_output,
                    focused=bool(node.get("focused")),
                    visible=bool(node.get("visible", True)),
                    minimized=False,
                    workspace=workspace,
                    xwayland=bool(props) or node.get("shell") == "xwayland",
                )
            )
        for child in node.get("nodes") or []:
            self._walk(child, scales, windows, workspace, current_output)
        for child in node.get("floating_nodes") or []:
            self._walk(child, scales, windows, workspace, current_output)

    def list_windows(self):
        outputs = self._scales()
        tree = self._json("get_tree")
        windows: list[Window] = []
        self._walk(tree, outputs, windows)
        return windows

    def _focus(self, window) -> None:
        if self.swaymsg is None:
            raise NativeFailure("MISSING_DEPENDENCY", "swaymsg is not on PATH")
        result = subprocess.run(
            [self.swaymsg, f"[con_id={window.id}]", "focus"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=4,
            check=False,
        )
        if result.returncode != 0:
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise NativeFailure(
                "FOCUS_FAILED", f"sway could not focus the window: {detail or 'command failed'}"
            )
