import os
import tempfile
import unittest
from pathlib import Path

from scripts.inventory_local_models import inventory


class InventoryTests(unittest.TestCase):
    def test_groups_hardlinks_and_ignores_small_or_unrelated_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            weights = root / "a.gguf"
            weights.write_bytes(b"weights")
            os.link(weights, root / "b.gguf")
            (root / "tiny.safetensors").write_bytes(b"x")
            (root / "archive.zip").write_bytes(b"unrelated data")

            report = inventory([root, root], 4)

        self.assertEqual(report["physical_files"], 1)
        self.assertEqual(report["bytes"], 7)
        self.assertEqual(report["errors"], [])
        self.assertEqual(
            report["weights"][0]["paths"], [str(weights), str(root / "b.gguf")]
        )
