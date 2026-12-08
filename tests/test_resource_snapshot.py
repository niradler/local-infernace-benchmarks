import unittest
from unittest.mock import patch

from scripts import resource_snapshot


class RunningDistroTests(unittest.TestCase):
    def inspect(self, running, requested):
        calls = []

        def probe(argv):
            calls.append(argv)
            text = running if argv[:2] == ["wsl", "--list"] else "fixture"
            return {"available": True, "exit_code": 0, "text": text}

        with (
            patch.object(resource_snapshot, "probe", side_effect=probe),
            patch.object(resource_snapshot, "gpu_memory", return_value=([1], [10])),
            patch.object(resource_snapshot, "host_memory", return_value={}),
            patch.object(resource_snapshot.platform, "system", return_value="Windows"),
            patch.object(
                resource_snapshot.configparser.ConfigParser, "read", return_value=[]
            ),
        ):
            result = resource_snapshot.snapshot(True, requested)
        return result, calls

    def test_stopped_distro_is_never_started(self):
        result, calls = self.inspect("docker-desktop", "Ubuntu")
        self.assertNotIn("wsl_guest_meminfo", result)
        self.assertFalse(any("-d" in call for call in calls))
        self.assertFalse(any("stats" in call for call in calls))

    def test_native_docker_is_pinned_to_local_socket(self):
        result, calls = self.inspect("\ufeffUbuntu\n", "Ubuntu")
        self.assertIn("wsl_guest_meminfo", result)
        command = next(call for call in calls if "stats" in call)
        self.assertEqual(command[:4], ["wsl", "-d", "Ubuntu", "--"])
        self.assertIn("unix:///var/run/docker.sock", command)
        self.assertIn("DOCKER_CONTEXT", command)
        self.assertNotIn("desktop-linux", command)

    def test_docker_desktop_keeps_explicit_context(self):
        result, calls = self.inspect("docker-desktop", "docker-desktop")
        self.assertEqual(result["docker_guest_meminfo"], result["wsl_guest_meminfo"])
        command = next(call for call in calls if "stats" in call)
        self.assertEqual(command[:3], ["docker", "--context", "desktop-linux"])

    def test_unavailable_wsl_returns_evidence_without_guest_probe(self):
        with (
            patch.object(
                resource_snapshot,
                "probe",
                return_value={"available": False, "error": "FileNotFoundError"},
            ) as mocked,
            patch.object(resource_snapshot, "gpu_memory", return_value=([], [])),
            patch.object(resource_snapshot, "host_memory", return_value={}),
            patch.object(resource_snapshot.platform, "system", return_value="Windows"),
            patch.object(
                resource_snapshot.configparser.ConfigParser, "read", return_value=[]
            ),
        ):
            result = resource_snapshot.snapshot(True, "Ubuntu")
        self.assertFalse(result["wsl_running"]["available"])
        self.assertNotIn("wsl_guest_meminfo", result)
        self.assertEqual(mocked.call_count, 2)

    def test_option_or_newline_in_distro_name_is_rejected(self):
        for name in ("--system", "Ubuntu\nother"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                resource_snapshot.snapshot(True, name)


if __name__ == "__main__":
    unittest.main()
