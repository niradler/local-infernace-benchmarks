import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.fetch_qwen4 import download, verify


class DownloadTests(unittest.TestCase):
    def test_should_publish_verified_ranges_in_order(self):
        parts = [b"abcd", b"efgh", b"ij"]
        payload = b"".join(parts)
        checksum = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch("scripts.fetch_qwen4.CHUNK", 4),
                patch(
                    "scripts.fetch_qwen4.FILES", {"test.gguf": (len(payload), checksum)}
                ),
                patch(
                    "scripts.fetch_qwen4.read_range",
                    side_effect=lambda url, index, size: parts[index],
                ),
            ):
                download(root, "test.gguf", workers=2)
            self.assertEqual((root / "test.gguf").read_bytes(), payload)

    def test_should_reject_corruption_that_has_the_expected_length(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "test.gguf"
            file.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                verify(file, 5, hashlib.sha256(b"right").hexdigest())


if __name__ == "__main__":
    unittest.main()
