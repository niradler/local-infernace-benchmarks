import unittest
from types import SimpleNamespace
from unittest.mock import patch

from scripts.benchmark import check_memory_floors, sample_gpu, sample_host


class MemoryGateTests(unittest.TestCase):
    def setUp(self):
        self.args = SimpleNamespace(
            min_free_vram_mib=1536, gpu_index=0, min_commit_headroom_mib=4096
        )

    def test_should_gate_commit_independently_of_free_physical_ram(self):
        gpu = {"min_free_mib": [2000]}
        with self.assertRaisesRegex(ValueError, "commit headroom crossed"):
            check_memory_floors(self.args, gpu, {"min_commit_headroom_mib": 2400})
        check_memory_floors(self.args, gpu, {"min_commit_headroom_mib": 4096})

    def test_should_fail_closed_when_required_telemetry_is_missing(self):
        with self.assertRaisesRegex(ValueError, "GPU telemetry is unavailable"):
            check_memory_floors(self.args, {"min_free_mib": []}, {})
        with self.assertRaisesRegex(ValueError, "Windows telemetry is unavailable"):
            check_memory_floors(
                self.args, {"min_free_mib": [2000]}, {"min_commit_headroom_mib": None}
            )

    def test_should_check_the_selected_gpu_and_allow_disabled_floors(self):
        self.args.gpu_index = 1
        with self.assertRaisesRegex(ValueError, "VRAM crossed"):
            check_memory_floors(self.args, {"min_free_mib": [2000, 1000]}, {})
        self.args.min_free_vram_mib = self.args.min_commit_headroom_mib = 0
        check_memory_floors(self.args, {}, {})

    def test_should_fail_if_telemetry_disappears_after_a_valid_baseline(self):
        with (
            patch(
                "scripts.benchmark.gpu_memory",
                side_effect=[([22000], [2000]), ([], [])],
            ),
            sample_gpu() as gpu,
        ):
            pass
        with self.assertRaisesRegex(ValueError, "telemetry is unavailable"):
            check_memory_floors(self.args, gpu, {})

    def test_should_capture_end_of_request_memory_and_release_monitors(self):
        with (
            patch(
                "scripts.benchmark.gpu_memory",
                side_effect=[([22000], [2000]), ([23000], [1000])],
            ),
            sample_gpu() as gpu,
        ):
            pass
        self.assertEqual(gpu["min_free_mib"], [1000])
        with (
            patch(
                "scripts.benchmark.host_memory",
                side_effect=[
                    {"commit_headroom_mib": 6000},
                    {"commit_headroom_mib": 2000},
                ],
            ),
            sample_host() as host,
        ):
            pass
        self.assertEqual(host["min_commit_headroom_mib"], 2000)
        self.assertEqual(host["count"], 2)
