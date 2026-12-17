import unittest

from cua_linux.windows import Window


def make_window(**changes):
    values = dict(
        id="w1",
        app_id="org.example",
        title="Example",
        pid=10,
        x=7,
        y=7,
        width=1522,
        height=900,
        scale=2.0,
        focused=True,
        visible=True,
    )
    values.update(changes)
    return Window(**values)


class WindowTests(unittest.TestCase):
    def test_physical_bounds(self):
        window = make_window()
        self.assertEqual(window.physical_x, 14)
        self.assertEqual(window.physical_y, 14)
        self.assertEqual(window.physical_width, 3044)
        self.assertEqual(window.physical_height, 1800)
        self.assertEqual(window.region, "7,7 1522x900")
        self.assertEqual(
            window.api("Example")["bounds"], {"x": 14, "y": 14, "width": 3044, "height": 1800}
        )

    def test_global_point_uses_physical_space(self):
        window = make_window()
        self.assertEqual(window.global_point(3, 4), (17, 18))

    def test_focused_window_counts_as_on_screen(self):
        self.assertTrue(make_window(visible=False).is_on_screen)
        self.assertFalse(make_window(visible=True, minimized=True).is_on_screen)
