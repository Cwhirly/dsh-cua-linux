import unittest

from cua_linux.options import Options


class OptionTests(unittest.TestCase):
    def test_input_blocked_flag(self):
        self.assertFalse(Options.from_env({}).input_blocked)
        self.assertTrue(Options.from_env({"DSH_CUA_LINUX_INPUT_BLOCKED": "1"}).input_blocked)
        self.assertTrue(Options.from_env({"DSH_CUA_LINUX_INPUT_BLOCKED": "true"}).input_blocked)
