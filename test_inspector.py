import struct
import unittest
from inspect_dmg import dependencies


def thin(cpu, cmd=12):
    name = b"/System/Library/Frameworks/AppKit.framework/Versions/C/AppKit"
    body = struct.pack("<6I", cmd, 88, 24, 0, 0, 0) + name.ljust(64, b"\0")
    return struct.pack("<8I", 0xfeedfacf, cpu, 3, 2, 1, len(body), 0, 0) + body


class InspectionTest(unittest.TestCase):
    def test_universal(self):
        a, b = thin(0x1000007), thin(0x100000c)
        header = struct.pack(">2I", 0xcafebabe, 2)
        header += struct.pack(">5I", 0x1000007, 3, 48, len(a), 0)
        header += struct.pack(">5I", 0x100000c, 3, 48+len(a), len(b), 0)
        self.assertEqual(dependencies(header+a+b), {"x86_64": ["AppKit"], "arm64": ["AppKit"]})

    def test_weak_link_is_not_required(self):
        self.assertEqual(dependencies(thin(0x100000c, 0x80000018)), {"arm64": []})

    def test_truncated(self):
        with self.assertRaises(ValueError):
            dependencies(thin(0x1000007)[:-1])

    def test_zero_length_command(self):
        data = bytearray(thin(0x1000007))
        struct.pack_into("<I", data, 36, 0)
        with self.assertRaises(ValueError):
            dependencies(data)

    def test_unknown_format(self):
        with self.assertRaises(ValueError):
            dependencies(bytes(64))
