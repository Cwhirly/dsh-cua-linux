import unittest

from cua_linux.errors import NativeFailure
from cua_linux.keyboard import chord, keysym, modifiers


class KeyboardTests(unittest.TestCase):
    def test_named_keys(self):
        self.assertEqual(keysym("enter"), "Return")
        self.assertEqual(keysym("Page_Up"), "Prior")
        self.assertEqual(keysym("Page_Down"), "Next")
        self.assertEqual(keysym("f5"), "F5")
        self.assertEqual(keysym(" "), "space")
        self.assertEqual(keysym("!"), "exclam")
        self.assertEqual(keysym("中"), "U4E2D")

    def test_chord(self):
        self.assertEqual(chord("t", ["control", "shift"]), "ctrl+shift+t")
        self.assertEqual(chord("a", None), "a")

    def test_unknown_modifier(self):
        with self.assertRaises(NativeFailure) as raised:
            modifiers(["hyper"])
        self.assertEqual(raised.exception.code, "INVALID_ARGUMENT")
