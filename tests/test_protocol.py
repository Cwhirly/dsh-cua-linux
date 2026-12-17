import io
import unittest
from unittest.mock import patch

from cua_linux import protocol


class FakeService:
    def __init__(self):
        self.blocked = None
        self.released = 0
        self.closed = 0
        self.input_blocked = False

    def set_input_blocked(self, blocked):
        self.blocked = blocked
        self.input_blocked = blocked

    def release_inputs(self):
        self.released += 1
        return []

    def close(self):
        self.closed += 1


class ProtocolTests(unittest.TestCase):
    def test_input_blocked_control_frame_releases_held_inputs(self):
        service = FakeService()
        stdin = io.StringIO('{"type":"inputBlocked","blocked":true}\n')
        stdout = io.StringIO()
        with (
            patch.object(protocol.sys, "stdin", stdin),
            patch.object(protocol.sys, "stdout", stdout),
        ):
            protocol.Server(service).serve()
        self.assertTrue(service.blocked)
        self.assertEqual(service.released, 1)
        self.assertEqual(service.closed, 1)
        self.assertEqual(stdout.getvalue(), "")

    def test_unblocked_control_frame_does_not_release(self):
        service = FakeService()
        stdin = io.StringIO('{"type":"inputBlocked","blocked":false}\n')
        stdout = io.StringIO()
        with (
            patch.object(protocol.sys, "stdin", stdin),
            patch.object(protocol.sys, "stdout", stdout),
        ):
            protocol.Server(service).serve()
        self.assertFalse(service.blocked)
        self.assertEqual(service.released, 0)

    def test_block_during_operation_releases_after_finish(self):
        service = FakeService()
        server = protocol.Server(service)
        server.active_id = "r1"
        server.set_input_blocked(True)
        self.assertTrue(service.blocked)
        self.assertEqual(service.released, 0)
        stdout = io.StringIO()
        with patch.object(protocol.sys, "stdout", stdout):
            server.finish("r1", {"id": "r1", "result": {}})
        self.assertEqual(service.released, 1)
        self.assertEqual(stdout.getvalue().strip(), '{"id":"r1","result":{}}')
