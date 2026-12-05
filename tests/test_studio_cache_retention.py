import unittest
from pathlib import Path
from types import SimpleNamespace

from scripts.studio_cache_retention import stale_downloads


class CacheRetentionTests(unittest.TestCase):
    def setUp(self):
        self.root = Path("retention-test-root").resolve()

    def repo(self, repo_id, access, modified, kind="model"):
        return SimpleNamespace(
            repo_type=kind,
            repo_id=repo_id,
            repo_path=self.root / ("models--" + repo_id.replace("/", "--")),
            size_on_disk=120,
            last_accessed=access,
            last_modified=modified,
        )

    def test_requires_recent_access_and_modification_to_both_be_absent(self):
        cache = SimpleNamespace(
            repos=[
                self.repo("lab/eligible", 10, 16),
                self.repo("lab/recently-used", 51, 16),
                self.repo("lab/recently-written", 10, 51),
                self.repo("lab/missing-access", 0, 16),
                self.repo("lab/unselected", 10, 16),
                self.repo("lab/dataset", 10, 16, kind="dataset"),
            ]
        )
        selected = {item.repo_id for item in cache.repos} - {"lab/unselected"}
        self.assertEqual(
            list(stale_downloads(cache, self.root, selected, 50)),
            [{"repo_id": "lab/eligible", "bytes": 120, "last_file_activity": 16}],
        )

    def test_rejects_repo_path_that_does_not_match_selected_cache(self):
        repo = self.repo("lab/eligible", 10, 16)
        repo.repo_path = self.root.parent / "models--lab--eligible"
        with self.assertRaisesRegex(ValueError, "outside the selected root"):
            list(
                stale_downloads(
                    SimpleNamespace(repos=[repo]), self.root, {repo.repo_id}, 50
                )
            )
