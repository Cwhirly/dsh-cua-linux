import json
import shutil
import subprocess

from ..errors import NativeFailure
from ..windows import Window
from .wayland import WaylandBackend


class HyprlandBackend(WaylandBackend):
    name = "hyprland"

    def __init__(self, options):
        super().__init__(options)
        self.hyprctl = shutil.which("hyprctl")

    def _json(self, *args: str):
        if self.hyprctl is None:
            raise NativeFailure("MISSING_DEPENDENCY", "hyprctl is not on PATH")
        try:
            result = subprocess.run(
                [self.hyprctl, *args, "-j"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=4,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise NativeFailure("BACKEND_TIMEOUT", "hyprctl did not answer within 4s") from error
        if result.returncode != 0:
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise NativeFailure("BACKEND_FAILED", f"hyprctl {args[0]} failed: {detail}")
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError as error:
            raise NativeFailure("BACKEND_FAILED", "hyprctl did not return valid JSON") from error

    def list_windows(self):
        monitors = self._json("monitors")
        scales = {
            int(monitor.get("id", -1)): float(monitor.get("scale") or 1.0) for monitor in monitors
        }
        clients = self._json("clients")
        windows: list[Window] = []
        for client in clients:
            if not client.get("mapped", True):
                continue
            at = client.get("at") or [0, 0]
            size = client.get("size") or [0, 0]
            workspace = client.get("workspace") or {}
            windows.append(
                Window(
                    id=str(client.get("address") or ""),
                    app_id=str(client.get("class") or ""),
                    title=str(client.get("title") or ""),
                    pid=client.get("pid")
                    if isinstance(client.get("pid"), int) and client.get("pid") > 0
                    else None,
                    x=float(at[0]),
                    y=float(at[1]),
                    width=float(size[0]),
                    height=float(size[1]),
                    scale=scales.get(int(client.get("monitor", -1)), 1.0),
                    output=str(client.get("monitor"))
                    if client.get("monitor") is not None
                    else None,
                    focused=client.get("focusHistoryID") == 0,
                    visible=not bool(client.get("hidden", False)),
                    minimized=False,
                    workspace=str(workspace.get("name")) if workspace else None,
                    xwayland=bool(client.get("xwayland")),
                    floating=bool(client.get("floating", False)),
                )
            )
        return windows

    def _dispatch(self, *args: str):
        return subprocess.run(
            [self.hyprctl, *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=4,
            check=False,
        )

    def _raise_floating(self) -> None:
        for args in (
            ("dispatch", "hl.dsp.window.bring_to_top()"),
            ("dispatch", "bringactivetotop"),
        ):
            if self._dispatch(*args).returncode == 0:
                return

    def _focus(self, window) -> None:
        if self.hyprctl is None:
            raise NativeFailure("MISSING_DEPENDENCY", "hyprctl is not on PATH")
        attempts = (
            ("dispatch", f'hl.dsp.focus({{ window = "address:{window.id}" }})'),
            ("dispatch", "focuswindow", f"address:{window.id}"),
        )
        detail = ""
        for args in attempts:
            result = self._dispatch(*args)
            if result.returncode == 0:
                if window.floating:
                    self._raise_floating()
                return
            detail = result.stderr.decode("utf-8", "replace").strip()
        raise NativeFailure(
            "FOCUS_FAILED", f"Hyprland could not focus the window: {detail or 'command failed'}"
        )
