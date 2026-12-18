import os
import struct
import subprocess
import sys
import tempfile
import unittest


class TestEntry(unittest.TestCase):
    def test_png_gate(self):
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, MAKEFUN_OUTPUT_DIR=d)
            subprocess.run([sys.executable, "-P", "-s", "main.py"],
                           check=True, env=env,
                           cwd=os.path.dirname(os.path.abspath(__file__)))
            with open(os.path.join(d, "entry.png"), "rb") as fh:
                data = fh.read()
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertLessEqual(len(data), 1048576)
        w, h = struct.unpack(">II", data[16:24])
        self.assertEqual((w, h), (1024, 1024))

    def test_deterministic(self):
        import main
        a = main.png_bytes(main.draw().downsample())
        b = main.png_bytes(main.draw().downsample())
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
