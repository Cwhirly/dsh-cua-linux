import struct

from .errors import NativeFailure


def dimensions(data: bytes) -> tuple[int, int]:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise NativeFailure("CAPTURE_FAILED", "The compositor did not return a PNG image")
    width, height = struct.unpack(">II", data[16:24])
    if width <= 0 or height <= 0:
        raise NativeFailure("CAPTURE_FAILED", "The captured PNG has an empty image size")
    return width, height
