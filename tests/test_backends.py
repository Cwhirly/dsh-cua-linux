import unittest
from types import SimpleNamespace
from unittest.mock import patch

from cua_linux.backends.hyprland import HyprlandBackend
from cua_linux.backends.niri import NiriBackend
from cua_linux.backends.sway import SwayBackend
from cua_linux.backends.umbriel import UmbrielBackend
from cua_linux.backends.x11 import X11Backend
from cua_linux.options import Options
from cua_linux.windows import Window


class FakeUmbriel(UmbrielBackend):
    def _json(self, *args):
        if args[0] == "outputs":
            return [{"name": "eDP-1", "enabled": True, "scale": 2.0}]
        return [
            {
                "id": "win-1",
                "app_id": "firefox",
                "title": "Firefox",
                "pid": 9,
                "x": 7,
                "y": 7,
                "w": 100,
                "h": 50,
                "output": "eDP-1",
                "active": True,
                "focused": True,
                "visible": True,
                "minimized": False,
                "workspace": "ws-1",
                "xwayland": False,
            }
        ]


class FakeSway(SwayBackend):
    def _json(self, kind):
        if kind == "get_outputs":
            return [{"name": "DP-1", "scale": 2.0}]
        return {
            "type": "root",
            "nodes": [
                {
                    "type": "output",
                    "name": "DP-1",
                    "nodes": [
                        {
                            "type": "workspace",
                            "name": "1",
                            "nodes": [
                                {
                                    "type": "con",
                                    "id": 4,
                                    "name": "Term",
                                    "app_id": "foot",
                                    "pid": 12,
                                    "window": 3,
                                    "rect": {"x": 10, "y": 20, "width": 300, "height": 200},
                                    "focused": True,
                                    "visible": True,
                                }
                            ],
                        }
                    ],
                }
            ],
        }


class FakeHyprland(HyprlandBackend):
    def _json(self, *args):
        if args[0] == "monitors":
            return [{"id": 0, "scale": 2.0}]
        return [
            {
                "address": "0xabc",
                "class": "foot",
                "title": "Term",
                "pid": 12,
                "at": [10, 20],
                "size": [300, 200],
                "monitor": 0,
                "workspace": {"name": "1"},
                "mapped": True,
                "hidden": False,
                "focusHistoryID": 0,
                "xwayland": False,
                "floating": True,
            }
        ]


class FakeNiri(NiriBackend):
    def _json(self, *args):
        if args[0] == "windows":
            return [
                {
                    "id": 7,
                    "title": "Term",
                    "app_id": "foot",
                    "pid": 12,
                    "is_focused": True,
                    "workspace_id": 1,
                }
            ]
        return [{"id": 7, "x": 10, "y": 20, "width": 300, "height": 200}]

    def _outputs(self):
        return [{"name": "DP-1", "x": 0, "y": 0, "width": 1000, "height": 800, "scale": 2.0}]


class FakeX11(X11Backend):
    def __init__(self, options):
        super().__init__(options)
        self.wmctrl = "/usr/bin/wmctrl"
        self.xdotool = "/usr/bin/xdotool"

    def _active_id(self):
        return "0x400004"

    def _window_class(self, window_id):
        return "Float_back.py"

    def _command(self, argv, timeout=4.0):
        return (
            b"0x00400004  0 923923 82   128  520  400  "
            b"float_back.py.Float_back.py  workstation Float Back\n"
        )


class BackendTests(unittest.TestCase):
    def test_umbriel_window_and_scale(self):
        window = FakeUmbriel(Options()).list_windows()[0]
        self.assertEqual(window.id, "win-1")
        self.assertEqual(
            window.api("Firefox")["bounds"],
            {"x": 14, "y": 14, "width": 200, "height": 100},
        )
        self.assertTrue(window.focused)

    def test_x11_window_class_uses_xdotool(self):
        backend = X11Backend(Options())
        backend.xdotool = "/usr/bin/xdotool"
        with patch(
            "cua_linux.backends.x11.subprocess.run",
            return_value=SimpleNamespace(returncode=0, stdout=b"Float_back.py\n", stderr=b""),
        ) as run:
            self.assertEqual(backend._window_class("0x400004"), "Float_back.py")
        self.assertEqual(
            run.call_args.args[0],
            ["/usr/bin/xdotool", "getwindowclassname", "0x400004"],
        )

    def test_sway_window(self):
        window = FakeSway(Options()).list_windows()[0]
        self.assertEqual(window.id, "4")
        self.assertEqual(window.app_id, "foot")
        self.assertEqual(window.output, "DP-1")
        self.assertEqual(window.physical_width, 600)
        self.assertTrue(window.focused)

    def test_hyprland_window(self):
        window = FakeHyprland(Options()).list_windows()[0]
        self.assertEqual(window.id, "0xabc")
        self.assertEqual(window.physical_height, 400)
        self.assertTrue(window.focused)
        self.assertFalse(window.minimized)
        self.assertTrue(window.floating)

    def test_niri_window(self):
        window = FakeNiri(Options()).list_windows()[0]
        self.assertEqual(window.id, "7")
        self.assertEqual(window.output, "DP-1")
        self.assertEqual(window.scale, 2.0)
        self.assertTrue(window.visible)

    def test_x11_window_columns(self):
        window = FakeX11(Options()).list_windows()[0]
        self.assertEqual(window.id, "0x400004")
        self.assertEqual(window.app_id, "Float_back.py")
        self.assertEqual(window.title, "Float Back")
        self.assertEqual(window.pid, 923923)
        self.assertEqual(
            (window.x, window.y, window.width, window.height),
            (82.0, 128.0, 520.0, 400.0),
        )
        self.assertTrue(window.focused)


class HyprlandFocusTests(unittest.TestCase):
    def setUp(self):
        self.backend = HyprlandBackend(Options())
        self.backend.hyprctl = "/usr/bin/hyprctl"
        self.window = Window(
            id="0xabc",
            app_id="foot",
            title="Term",
            pid=12,
            x=0,
            y=0,
            width=100,
            height=100,
        )

    def test_lua_dispatch_is_preferred(self):
        with patch(
            "cua_linux.backends.hyprland.subprocess.run",
            return_value=SimpleNamespace(returncode=0, stderr=b""),
        ) as run:
            self.backend._focus(self.window)
        self.assertEqual(run.call_count, 1)
        self.assertEqual(
            run.call_args.args[0][1:],
            ["dispatch", 'hl.dsp.focus({ window = "address:0xabc" })'],
        )

    def test_lua_dispatch_raises_floating_window(self):
        self.window = Window(
            id="0xabc",
            app_id="foot",
            title="Term",
            pid=12,
            x=0,
            y=0,
            width=100,
            height=100,
            floating=True,
        )
        with patch(
            "cua_linux.backends.hyprland.subprocess.run",
            return_value=SimpleNamespace(returncode=0, stderr=b""),
        ) as run:
            self.backend._focus(self.window)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(
            run.call_args_list[1].args[0][1:],
            ["dispatch", "hl.dsp.window.bring_to_top()"],
        )

    def test_legacy_dispatch_is_a_fallback(self):
        results = [
            SimpleNamespace(returncode=1, stderr=b"not a Lua dispatch"),
            SimpleNamespace(returncode=0, stderr=b""),
        ]
        with patch("cua_linux.backends.hyprland.subprocess.run", side_effect=results) as run:
            self.backend._focus(self.window)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(
            run.call_args_list[1].args[0][1:],
            ["dispatch", "focuswindow", "address:0xabc"],
        )
