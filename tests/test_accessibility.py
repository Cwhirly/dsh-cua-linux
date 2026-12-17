import unittest
from types import SimpleNamespace

from cua_linux import accessibility
from cua_linux.accessibility import Accessibility
from cua_linux.windows import Window


class FakeStates:
    def contains(self, _state):
        return True


class FakeComponent:
    def __init__(self, bounds):
        self.bounds = bounds

    def get_extents(self, _coordinate):
        return SimpleNamespace(**self.bounds)


class FakeAction:
    def __init__(self, names):
        self.names = names

    def get_n_actions(self):
        return len(self.names)

    def get_action_name(self, index):
        return self.names[index]


class Node:
    def __init__(self, role, name, bounds, children=(), actions=()):
        self.role = role
        self.name = name
        self.bounds = bounds
        self.children = list(children)
        self.actions = list(actions)

    def get_role_name(self):
        return self.role

    def get_name(self):
        return self.name

    def get_child_count(self):
        return len(self.children)

    def get_child_at_index(self, index):
        return self.children[index]

    def get_state_set(self):
        return FakeStates()

    def get_component_iface(self):
        return FakeComponent(self.bounds) if self.bounds else None

    def get_action_iface(self):
        return FakeAction(self.actions) if self.actions else None

    def get_text_iface(self):
        return None

    def get_value_iface(self):
        return None

    def get_editable_text_iface(self):
        return None


WINDOW = Window(
    id="w1",
    app_id="demo",
    title="CUA Linux Test",
    pid=1,
    x=430,
    y=10,
    width=420,
    height=700,
    scale=1.0,
)

SHADOW_WINDOW = Window(
    id="w2",
    app_id="demo",
    title="CUA Linux Test",
    pid=1,
    x=16,
    y=16,
    width=606,
    height=668,
    scale=1.0,
)

SCALED_WINDOW = Window(
    id="w4",
    app_id="demo",
    title="CUA Linux Test",
    pid=1,
    x=0,
    y=0,
    width=630,
    height=350,
    scale=2.0,
)


def build_app(frame_bounds, button_bounds=None):
    button = Node(
        "push button",
        "Press me",
        button_bounds or {"x": 16, "y": 44, "width": 388, "height": 32},
        actions=("click",),
    )
    frame = Node(
        "frame",
        "CUA Linux Test",
        frame_bounds,
        children=[button],
    )
    return Node(
        "application", "python3", {"x": 0, "y": 0, "width": 1, "height": 1}, children=[frame]
    )


@unittest.skipIf(accessibility.Atspi is None, "python-gobject AT-SPI is not available")
class AccessibilityTreeTests(unittest.TestCase):
    def snapshot(self, app, window, windows=None):
        return Accessibility().snapshot(
            app,
            window,
            max_elements=100,
            max_depth=10,
            include_menus=False,
            details=True,
            windows=windows,
        )

    def button(self, tree):
        return next(element for element in tree.elements.values() if element.role == "AXButton")

    def test_window_relative_extents_become_global(self):
        app = build_app({"x": 0, "y": 0, "width": 420, "height": 700})
        tree = self.snapshot(app, WINDOW)
        button = self.button(tree)
        self.assertEqual(button.bounds["x"], 446)
        self.assertEqual(button.bounds["y"], 54)
        self.assertIn("bounds=[446,54,388,32]", tree.text)

    def test_global_extents_stay_unchanged(self):
        app = build_app(
            {"x": 430, "y": 10, "width": 420, "height": 700},
            {"x": 446, "y": 54, "width": 388, "height": 32},
        )
        tree = self.snapshot(app, WINDOW)
        button = self.button(tree)
        self.assertEqual(button.bounds["x"], 446)
        self.assertEqual(button.bounds["y"], 54)

    def test_app_level_tree_maps_windows_and_offsets(self):
        app = build_app({"x": 0, "y": 0, "width": 420, "height": 700})
        tree = self.snapshot(app, None, [WINDOW])
        button = self.button(tree)
        self.assertEqual(button.window_id, "w1")
        self.assertEqual(button.bounds["x"], 446)
        self.assertIn("AXApplication", tree.text)

    def test_window_relative_extents_exclude_csd_shadow_margins(self):
        app = build_app(
            {"x": 0, "y": 0, "width": 696, "height": 758},
            {"x": 61, "y": 137, "width": 574, "height": 32},
        )
        tree = self.snapshot(app, SHADOW_WINDOW)
        button = self.button(tree)
        self.assertEqual(button.bounds["x"], 32)
        self.assertEqual(button.bounds["y"], 108)
        self.assertEqual(button.bounds["width"], 574)

    def test_shadow_margin_with_window_at_origin(self):
        at_origin = Window(
            id="w3",
            app_id="demo",
            title="CUA Linux Test",
            pid=1,
            x=0,
            y=0,
            width=606,
            height=668,
            scale=1.0,
        )
        app = build_app(
            {"x": 0, "y": 0, "width": 696, "height": 758},
            {"x": 61, "y": 137, "width": 574, "height": 32},
        )
        button = self.button(self.snapshot(app, at_origin))
        self.assertEqual(button.bounds["x"], 16)
        self.assertEqual(button.bounds["y"], 92)

    def test_window_root_reports_compositor_geometry(self):
        app = build_app(
            {"x": 0, "y": 0, "width": 696, "height": 758},
            {"x": 61, "y": 137, "width": 574, "height": 32},
        )
        tree = self.snapshot(app, SHADOW_WINDOW)
        root = next(element for element in tree.elements.values() if element.role == "AXWindow")
        self.assertEqual(root.bounds, {"x": 16, "y": 16, "width": 606, "height": 668})

    def test_tree_bounds_use_physical_screenshot_pixels(self):
        app = build_app(
            {"x": 0, "y": 0, "width": 630, "height": 350},
            {"x": 16, "y": 44, "width": 598, "height": 32},
        )
        tree = self.snapshot(app, SCALED_WINDOW)
        button = self.button(tree)
        self.assertEqual(button.bounds["width"], 598)
        self.assertIn("bounds=[32,88,1196,64]", tree.text)
        self.assertIn("AXWindow", tree.text)
        self.assertIn("bounds=[0,0,1260,700]", tree.text)
