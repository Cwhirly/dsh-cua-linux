import unittest

from cua_linux.accessibility import Element, Tree
from cua_linux.apps import AppEntry, AppSelection
from cua_linux.errors import NativeFailure
from cua_linux.service import Service
from cua_linux.windows import Window


class FakeDriver:
    def __init__(self):
        self.calls = []

    def move(self, x, y):
        self.calls.append(("move", round(x), round(y)))

    def click(self, button, count, hold):
        self.calls.append(("click", button, count, hold))

    def down(self, button):
        self.calls.append(("down", button))

    def up(self, button):
        self.calls.append(("up", button))

    def scroll(self, dx, dy):
        self.calls.append(("scroll", dx, dy))

    def key(self, value):
        self.calls.append(("key", value))

    def key_down(self, value):
        self.calls.append(("key_down", value))

    def key_up(self, value):
        self.calls.append(("key_up", value))

    def type_text(self, text):
        self.calls.append(("type_text", text))


class FakeClipboard:
    def __init__(self):
        self.value = None
        self.writes = []

    def read(self, max_bytes, timeout=1):
        return self.value

    def write(self, text, mime="text/plain", timeout=2):
        self.writes.append((text, mime))
        self.value = text

    def clear(self):
        self.value = None


class FakeBackend:
    def __init__(self):
        self.driver = FakeDriver()
        self.clipboard_value = FakeClipboard()
        self.activated = []

    def list_windows(self):
        return [WINDOW]

    def input(self):
        return self.driver

    def clipboard(self):
        return self.clipboard_value

    def activate(self, window):
        self.activated.append(window.id)
        return True

    def show(self, window):
        return self.activate(window)

    def capture(self, window):
        return b"\x89PNG\r\n\x1a\n" + b"\x00" * 17, 200, 100

    def permissions(self):
        return {"accessibility": True, "screenRecording": True, "sessionLocked": False}

    def describe(self):
        return "fake"

    def close(self):
        pass


class FakeCatalog:
    def __init__(self):
        self.entry = AppEntry("test.desktop", "Test", "test.desktop", "/usr/bin/test", "theme:test")

    def entry_for_window(self, window):
        return self.entry

    def resolve(self, selector, windows):
        return AppSelection(self.entry, {10}, True)

    def launch(self, selected):
        pass

    def wait_for_windows(self, backend, key, timeout=5):
        return True


class FakeAccessibility:
    def __init__(self):
        self.elements = {}

    def app_for(self, pid, title=""):
        return object()

    def snapshot(self, app, window, **kwargs):
        element = Element(
            object(),
            "AXButton",
            "Open",
            {"x": 20, "y": 30, "width": 40, "height": 20},
            ["click"],
            "win-1",
        )
        self.elements = {"e1": element}
        return Tree(text='- AXWindow "Example"\n  - AXButton [e1] "Open"', elements=self.elements)

    def element_center(self, element):
        bounds = element.bounds
        return (bounds["x"] + bounds["width"] / 2, bounds["y"] + bounds["height"] / 2)

    def invoke(self, element, action=None):
        return True

    def invoke_action(self, element, action=None):
        return True

    def set_value(self, element, value):
        return True

    def select_text(self, element, text, prefix=None, suffix=None, selection_type="text"):
        return True


WINDOW = Window(
    id="win-1",
    app_id="test",
    title="Example",
    pid=10,
    x=10,
    y=20,
    width=100,
    height=50,
    scale=2.0,
    focused=True,
    visible=True,
)


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.backend = FakeBackend()
        self.service = Service(self.backend)
        self.service.catalog = FakeCatalog()
        self.service.accessibility = FakeAccessibility()
        self.handle = self.service.add_handle(AppSelection(self.service.catalog.entry, {10}, True))

    def call(self, method, **params):
        params["appHandle"] = self.handle
        return self.service.dispatch(method, params)

    def test_list_windows_and_get_app_shape(self):
        rows = self.call("listWindows")
        self.assertEqual(rows[0]["windowId"], "win-1")
        selected = self.call("getApp", selector="test.desktop")
        self.assertEqual(selected["name"], "Test")
        self.assertTrue(selected["running"])
        self.assertIsNotNone(selected["authorization"]["id"])

    def test_click_uses_physical_bounds_and_focuses(self):
        result = self.call("click", windowId="win-1", x=5, y=6)
        self.assertTrue(result["dispatched"])
        self.assertEqual(self.backend.activated, ["win-1"])
        self.assertIn(("move", 25, 46), self.backend.driver.calls)
        self.assertIn(("click", "left", 1, 0), self.backend.driver.calls)

    def test_element_click_converts_screen_logical_center(self):
        state = self.call("getState", windowId="win-1", maxElements=10, maxDepth=3)
        result = self.call(
            "click",
            windowId="win-1",
            snapshotId=state["snapshotId"],
            elementId="e1",
        )
        self.assertTrue(result["dispatched"])
        self.assertIn(("move", 80, 80), self.backend.driver.calls)

    def test_state_without_window_reports_null_window(self):
        state = self.call("getState", maxElements=10, maxDepth=3)
        self.assertIsNone(state["windowId"])
        self.assertIn("AXWindow", state["tree"])

    def test_screenshot_reports_native_bounds(self):
        shot = self.call("screenshot", windowId="win-1")
        self.assertEqual(shot["bounds"]["width"], 200)
        self.assertEqual(shot["pixelWidth"], 200)

    def test_held_key_is_reported_and_released(self):
        self.call("sendKeyEvent", windowId="win-1", key="a", direction="down")
        held = self.service.dispatch("getHeldInputs", {})
        self.assertEqual(held[0]["key"], "a")
        released = self.service.dispatch("releaseHeldInputs", {})
        self.assertEqual(len(released), 1)
        self.assertIn(("key_up", "a"), self.backend.driver.calls)

    def test_blocked_input_rejects_pointer_and_keyboard(self):
        self.service.set_input_blocked(True)
        with self.assertRaises(NativeFailure) as raised:
            self.call("click", windowId="win-1", x=1, y=1)
        self.assertEqual(raised.exception.code, "SYSTEM_INPUT_DISABLED")
        self.assertEqual(self.backend.activated, [])
        self.assertEqual(self.backend.driver.calls, [])

    def test_capabilities_report_blocked_system_input(self):
        self.service.set_input_blocked(True)
        capabilities = self.service.dispatch("getCapabilities", {})
        self.assertEqual(capabilities["platform"], "linux")
        self.assertFalse(capabilities["systemInput"])
