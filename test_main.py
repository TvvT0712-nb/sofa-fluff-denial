import hashlib
import os
import struct
import subprocess
import sys
import tempfile
import unittest


class EntryImageTest(unittest.TestCase):
    def run_entry(self, out_dir):
        env = dict(os.environ, MAKEFUN_OUTPUT_DIR=out_dir)
        subprocess.run([sys.executable, "main.py"], check=True, env=env,
                       cwd=os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(out_dir, "entry.png"), "rb") as fh:
            return fh.read()

    def test_png_spec(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = self.run_entry(tmp)
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", data[16:24]), (1024, 1024))
        self.assertLessEqual(len(data), 1_048_576)

    def test_deterministic(self):
        with tempfile.TemporaryDirectory() as a, \
                tempfile.TemporaryDirectory() as b:
            self.assertEqual(hashlib.sha256(self.run_entry(a)).hexdigest(),
                             hashlib.sha256(self.run_entry(b)).hexdigest())


if __name__ == "__main__":
    unittest.main()
