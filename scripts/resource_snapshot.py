"""Save read-only host, GPU and optional running-WSL resource evidence."""

import argparse
import configparser
import json
import platform
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

if __package__:
    from .benchmark import gpu_memory, host_memory
else:
    from benchmark import gpu_memory, host_memory


def probe(argv):
    try:
        result = subprocess.run(argv, capture_output=True, timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"available": False, "error": type(error).__name__}
    encoding = "utf-16-le" if b"\x00" in result.stdout[:100] else "utf-8"
    return {
        "available": result.returncode == 0,
        "exit_code": result.returncode,
        "text": result.stdout.decode(encoding, errors="replace").strip(),
    }


def snapshot(include_wsl=False, wsl_distro="docker-desktop"):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._ -]{0,127}", wsl_distro):
        raise ValueError("Invalid WSL distro name")
    used, free = gpu_memory()
    report = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "os": platform.platform(),
        "host_memory": host_memory(),
        "gpu_used_mib": used,
        "gpu_free_mib": free,
    }
    if include_wsl and platform.system() == "Windows":
        config = configparser.ConfigParser(interpolation=None)
        try:
            found = config.read(Path.home() / ".wslconfig", encoding="utf-8-sig")
            report["wsl_config"] = {
                "available": bool(found),
                "settings": {
                    f"{section}.{key}": config.get(section, key, fallback=None)
                    for section, key in (
                        ("wsl2", "memory"),
                        ("wsl2", "swap"),
                        ("wsl2", "processors"),
                        ("wsl2", "pageReporting"),
                        ("experimental", "autoMemoryReclaim"),
                        ("general", "instanceIdleTimeout"),
                    )
                },
            }
        except (configparser.Error, OSError) as error:
            report["wsl_config"] = {"available": False, "error": type(error).__name__}
        report["wsl_host_process"] = probe(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                (
                    "Get-Process vmmemWSL -ErrorAction SilentlyContinue | "
                    "Select-Object Id,PrivateMemorySize64,WorkingSet64 | ConvertTo-Json -Compress"
                ),
            ]
        )
        running = probe(["wsl", "--list", "--running", "--quiet"])
        report["wsl_running"] = running
        report["wsl_distro"] = wsl_distro
        names = {
            line.strip().lstrip("\ufeff")
            for line in running.get("text", "").splitlines()
        }
        if running["available"] and wsl_distro in names:
            report["wsl_guest_meminfo"] = probe(
                [
                    "wsl",
                    "-d",
                    wsl_distro,
                    "--",
                    "cat",
                    "/proc/meminfo",
                ]
            )
            if wsl_distro == "docker-desktop":
                report["docker_guest_meminfo"] = report["wsl_guest_meminfo"]
                docker = ["docker", "--context", "desktop-linux"]
            else:
                docker = [
                    "wsl",
                    "-d",
                    wsl_distro,
                    "--",
                    "env",
                    "-u",
                    "DOCKER_HOST",
                    "-u",
                    "DOCKER_CONTEXT",
                    "docker",
                    "--host",
                    "unix:///var/run/docker.sock",
                ]
            report["docker_containers"] = probe(
                docker
                + [
                    "stats",
                    "--no-stream",
                    "--format",
                    "{{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}",
                ]
            )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-wsl", action="store_true")
    parser.add_argument(
        "--wsl-distro",
        default="docker-desktop",
        help="Inspect this distro only if already running; native Docker is pinned to its local Unix socket",
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(
            snapshot(args.include_wsl, args.wsl_distro),
            output,
            indent=2,
            allow_nan=False,
        )
        output.write("\n")


if __name__ == "__main__":
    main()
