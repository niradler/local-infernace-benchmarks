"""Pinned model storage, owned llama-server processes and empirical profile selection."""

import hashlib
import json
import logging
import os
import re
import secrets
import socket
import stat
import statistics
import subprocess
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

from scripts.benchmark import Client, bench_context, bench_embed, sample_gpu
from scripts.fetch_qwen4 import download, partial_paths, verify

LOG = logging.getLogger(__name__)
NAME = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}"
SHA256 = r"[0-9a-f]{64}"
DAY = 86400
DEVICE_NAME = r"(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])"


def bounded(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"Expected an integer between {low} and {high}")
    return value


def name(value, pattern=NAME):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError("Invalid registry identifier")
    return value


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True)
class Model:
    alias: str
    repo: str
    revision: str
    entrypoint: str
    files: dict
    context: int
    workload: str
    pinned: bool
    profiles: dict
    default: str

    @property
    def storage_id(self):
        return digest([self.alias, self.repo, self.revision, self.files])

    @property
    def tuning_id(self):
        return digest(
            [self.storage_id, self.context, self.workload, self.profiles, self.default]
        )


def load_registry(path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not 1 <= len(raw) <= 50:
        raise ValueError("Registry must contain 1–50 model aliases")
    models = {}
    for alias, item in raw.items():
        name(alias)
        name(item["repo"], f"{NAME}/{NAME}")
        name(item["revision"], r"[a-f0-9]{7,40}")
        files = {}
        for remote, fields in item["files"].items():
            if not remote.endswith(".gguf") or any(
                not re.fullmatch(NAME, part)
                or part.endswith(".")
                or re.fullmatch(DEVICE_NAME, part.split(".", 1)[0])
                for part in remote.split("/")
            ):
                raise ValueError("Checkpoint paths must be relative GGUF paths")
            files[remote] = (
                bounded(fields["size"], 1, 10**13),
                name(fields["sha256"], SHA256),
            )
        if len({remote.casefold() for remote in files}) != len(files):
            raise ValueError("Duplicate checkpoint paths")
        if item["entrypoint"] not in files or len(files) > 32:
            raise ValueError("Entrypoint must be one of up to 32 pinned files")
        profiles = item["profiles"]
        if (
            not isinstance(profiles, dict)
            or item["default_profile"] not in profiles
            or len(profiles) > 8
        ):
            raise ValueError("Choose a default from up to eight runtime profiles")
        for key, profile in profiles.items():
            name(key)
            batch = bounded(profile["batch"], 128, 4096)
            bounded(profile["ubatch"], 128, batch)
            bounded(profile["cpu_expert_layers"], 0, 512)
            if "gpu_layers" in profile:
                bounded(profile["gpu_layers"], 0, 999)
            if (
                profile["kv"] not in {"f16", "q8_0", "q4_0", "fp8", "seal2"}
                or type(profile["lazy_engram"]) is not bool
            ):
                raise ValueError("Invalid KV type or Engram setting")
            if "drafter" in profile and profile["drafter"] not in {"none", "mtp"}:
                raise ValueError("Unsupported managed drafter")
            if "vram_budget_gb" in profile:
                bounded(profile["vram_budget_gb"], 8, 24)
            if "moe_host_mib" in profile:
                bounded(profile["moe_host_mib"], 0, 8192)
            if "vision" in profile and type(profile["vision"]) is not bool:
                raise ValueError("Vision must be a boolean")
            if (
                "default_thinking" in profile
                and type(profile["default_thinking"]) is not bool
            ):
                raise ValueError("Default thinking must be a boolean")
            if profile.get("vision") and profile.get("vision_projector") not in files:
                raise ValueError("The vision projector must be a pinned model file")
        workload = item.get("workload", "chat")
        pinned = item.get("pinned", False)
        if workload not in {"chat", "embed"} or type(pinned) is not bool:
            raise ValueError("Invalid workload or pin setting")
        models[alias] = Model(
            alias,
            item["repo"],
            item["revision"],
            item["entrypoint"],
            files,
            bounded(item["context"], 1024, 1048576),
            workload,
            pinned,
            profiles,
            item["default_profile"],
        )
    return models


def plain_path(path):
    try:
        entry = path.lstat()
    except FileNotFoundError:
        return path
    reparse = getattr(entry, "st_file_attributes", 0) & getattr(
        stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0
    )
    if stat.S_ISLNK(entry.st_mode) or reparse:
        raise ValueError("Model cache paths may not use symlinks or junctions")
    return path


class Cache:
    def __init__(self, root, workers):
        plain_path(root)
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        marker = plain_path(self.root / ".workstation-model-cache-v1")
        if not marker.exists():
            if any(self.root.iterdir()):
                raise ValueError("Choose an empty dedicated cache directory")
            try:
                marker.touch(exist_ok=False)
            except FileExistsError:
                pass
        if not marker.is_file():
            raise ValueError("Invalid cache ownership marker")
        self.workers = workers
        self.state = {}

    @contextmanager
    def exclusive(self):
        with plain_path(self.root / ".lock").open("a+b") as file:
            if file.seek(0, os.SEEK_END) == 0:
                file.write(b"0")
                file.flush()
            file.seek(0)
            try:
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise ValueError(
                    "The managed cache is in use by another process"
                ) from None
            state = plain_path(self.root / "state.json")
            if state.exists():
                self.state = json.loads(state.read_text(encoding="utf-8"))
            yield self

    def save(self):
        pending = plain_path(self.root / ".state.tmp")
        with pending.open("w", encoding="utf-8") as out:
            json.dump(self.state, out, indent=2, allow_nan=False)
            out.flush()
            os.fsync(out.fileno())
        pending.replace(self.root / "state.json")

    def path(self, model, relative=None):
        path = plain_path(self.root / f"model-{model.storage_id}")
        if relative:
            for part in relative.split("/"):
                path = plain_path(path / part)
        return path

    def entry(self, model):
        return self.state.setdefault(model.storage_id, {})

    def touch(self, model, now=None):
        self.entry(model)["last_used"] = now if now is not None else time.time()
        self.save()

    def ensure(self, model):
        entry = self.entry(model)
        if entry.get("evicting"):
            self.reclaim(model)
        marks = {}
        for remote, (size, checksum) in model.files.items():
            target = self.path(model, remote)
            artifacts = tuple(
                plain_path(path) for path in partial_paths(target, checksum)
            )
            missing = not target.is_file()
            if missing:
                LOG.info("Downloading %s for %s", remote, model.alias)
                download(
                    self.path(model),
                    remote,
                    self.workers,
                    files=model.files,
                    base=f"https://huggingface.co/{model.repo}/resolve/{model.revision}",
                )
            info = target.stat()
            mark = [info.st_size, info.st_mtime_ns]
            if not missing and mark != entry.get("verified_files", {}).get(remote):
                verify(target, size, checksum)
            marks[remote] = mark
            # POSIX publication uses a hard link; retaining the partial would pin the disk blocks.
            for path in artifacts:
                path.unlink(missing_ok=True)
        entry["verified_files"] = marks
        self.touch(model)
        return self.path(model, model.entrypoint)

    def reclamation_paths(self, model):
        paths = []
        for remote, (_, checksum) in model.files.items():
            target = self.path(model, remote)
            paths.extend(
                [
                    target,
                    *(plain_path(path) for path in partial_paths(target, checksum)),
                ]
            )
        return paths

    def reclaim(self, model):
        entry = self.entry(model)
        paths = self.reclamation_paths(model)
        entry["evicting"] = True
        self.save()
        for path in paths:
            path.unlink(missing_ok=True)
        entry.pop("verified_files", None)
        entry.pop("evicting")
        self.save()

    def prune(self, models, *, retention_days=90, active=None, apply=False, now=None):
        cutoff = (now if now is not None else time.time()) - retention_days * DAY
        results = []
        for model in models.values():
            entry = self.state.get(model.storage_id, {})
            stale = entry.get("last_used", float("inf")) <= cutoff
            eligible = entry.get("evicting") or (stale and entry.get("verified_files"))
            if model.pinned or model.storage_id == active or not eligible:
                continue
            paths = [path for path in self.reclamation_paths(model) if path.is_file()]
            if paths or entry.get("evicting"):
                total = sum(path.stat().st_size for path in paths)
                if apply:
                    self.reclaim(model)
                results.append({"model": model.alias, "bytes": total, "evicted": apply})
        return results


class Runtime:
    def __init__(self, executable, startup_timeout=180):
        self.executable = executable.resolve(strict=True)
        self.startup_timeout = startup_timeout
        self.process = None
        self.active = None
        self.profile = None
        self.client = None

    def host_id(self):
        with self.executable.open("rb") as file:
            binary = hashlib.file_digest(file, "sha256").hexdigest()
        try:
            gpu = subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=name,memory.total,driver_version",
                    "--format=csv,noheader",
                ],
                timeout=3,
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
        except (OSError, subprocess.SubprocessError):
            gpu = "telemetry unavailable"
        return digest([binary, gpu])

    def stop(self):
        child = self.process
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=10)
        self.process = self.active = self.profile = self.client = None

    def start(self, model, checkpoint, profile_name, *, stopping=None):
        if (
            self.active == model.storage_id
            and self.profile == profile_name
            and self.process is not None
            and self.process.poll() is None
        ):
            return self.client
        self.stop()
        profile = model.profiles[profile_name]
        if profile["kv"] not in {"f16", "q8_0", "q4_0"}:
            raise ValueError("This KV format requires the Seppia runtime")
        gpu_layers = profile.get("gpu_layers")
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        key = secrets.token_urlsafe(32)
        env = {
            name: value
            for name, value in os.environ.items()
            if not name.startswith("LLAMA_ARG_")
            and name not in {"WORKSTATION_API_KEY", "BENCH_API_KEY"}
        }
        env["LLAMA_API_KEY"] = key
        args = [
            str(self.executable),
            "-m",
            str(checkpoint),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--alias",
            model.alias,
            "-c",
            str(model.context),
            "--parallel",
            "1",
            "--fit",
            "on" if gpu_layers is None else "off",
            "--fit-ctx",
            str(model.context),
            "--flash-attn",
            "on",
            "-ctk",
            profile["kv"],
            "-ctv",
            profile["kv"],
            "-b",
            str(profile["batch"]),
            "-ub",
            str(profile["ubatch"]),
            "--spec-type",
            "none",
            "--no-context-shift",
            "--jinja",
        ]
        if gpu_layers is not None:
            args += ["-ngl", str(gpu_layers)]
        if profile["cpu_expert_layers"]:
            args += ["--n-cpu-moe", str(profile["cpu_expert_layers"])]
        if profile["lazy_engram"]:
            args += [
                "--load-mode",
                "mmap",
                "--lazy-mode",
                "on",
                "-ot",
                "per_layer_token_embd=CPU",
            ]
        if model.workload == "embed":
            args += ["--embeddings", "--pooling", "mean"]
        if stopping is not None and stopping.is_set():
            raise RuntimeError("Workstation is shutting down")
        child = self.process = subprocess.Popen(
            args,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        origin = f"http://127.0.0.1:{port}"
        probe = Client(origin, key, 2)
        deadline = time.monotonic() + self.startup_timeout
        while child.poll() is None and time.monotonic() < deadline:
            if stopping is not None and stopping.is_set():
                self.stop()
                raise RuntimeError("Workstation is shutting down")
            try:
                models, _ = probe.request("/v1/models")
                props, _ = probe.request("/props")
            except (OSError, ValueError):
                time.sleep(1)
                continue
            if any(entry.get("id") == model.alias for entry in models.get("data", [])):
                actual = props.get("default_generation_settings", {}).get("n_ctx")
                if actual != model.context:
                    self.stop()
                    raise ValueError(
                        f"Runtime reported context {actual}, expected {model.context}"
                    )
                self.active, self.profile = model.storage_id, profile_name
                self.client = Client(origin, key, 1800)
                return self.client
        code = child.poll()
        self.stop()
        raise RuntimeError(f"Model runtime did not become ready (exit code {code})")


class SeppiaRuntime(Runtime):
    """Own one Seppia worker, reusing the gateway's idle lifecycle."""

    stream_usage = True

    def __init__(self, executable, startup_timeout=180):
        super().__init__(executable, startup_timeout)
        self.key_file = None

    def stop(self):
        super().stop()
        if self.key_file is not None:
            plain_path(self.key_file).write_text("expired", encoding="utf-8")

    def supports_images_for(self, model, profile_name):
        return model.profiles[profile_name].get("vision", False)

    def start(self, model, checkpoint, profile_name, *, stopping=None):
        if (
            self.active == model.storage_id
            and self.profile == profile_name
            and self.process is not None
            and self.process.poll() is None
        ):
            return self.client
        self.stop()
        profile = model.profiles[profile_name]
        if model.workload != "chat" or profile["kv"] not in {"fp8", "seal2"}:
            raise ValueError("Seppia requires a chat profile with FP8 or Seal2 KV")
        model_root = checkpoint.parents[len(Path(model.entrypoint).parts) - 1]
        vision = profile.get("vision", False)
        projector = model_root / profile["vision_projector"] if vision else None
        if projector is not None and not projector.is_file():
            raise ValueError("The verified vision projector is missing")
        host_budget = profile.get("moe_host_mib", 0)
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        key = secrets.token_urlsafe(32)
        # mkdtemp creates a private directory on POSIX and inherits the user's Temp ACL on Windows.
        # Credentials never enter argv, inherited environment variables, or the model cache.
        private = Path(tempfile.mkdtemp(prefix="local-inference-keys-"))
        self.key_file = plain_path(private / f"seppia-{os.getpid()}.key")
        self.key_file.write_text(key, encoding="utf-8")
        env = {
            name: value
            for name, value in os.environ.items()
            if not name.startswith("LLAMA_ARG_")
            and not any(
                word in name.upper()
                for word in ("TOKEN", "SECRET", "PASSWORD", "API_KEY")
            )
        }
        env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
        args = [
            str(self.executable),
            "serve",
            str(checkpoint),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--model-id",
            model.alias,
            "--api-key-file",
            str(self.key_file),
            "--cors-origin",
            "off",
            "--vision",
            str(projector) if vision else "off",
            "--ctx",
            str(model.context),
            "--drafter",
            profile.get("drafter", "mtp"),
            "--quant",
            "kv="
            + ("int8" if profile["kv"] == "fp8" else "seal2")
            + (",vision=bf16" if vision else ""),
            "--embed-host",
            "on",
            "--vram-budget",
            f"{profile.get('vram_budget_gb', 21)}gb",
            "--prefill-chunk",
            str(profile["batch"]),
            "--moe-host-mb",
            str(host_budget) if host_budget else "off",
            "--kv-host-budget",
            "off",
            "--kv-disk",
            "off",
            "--qcache-dir",
            str(model_root.parent / ".seppia-qcache"),
        ]
        if stopping is not None and stopping.is_set():
            self.stop()
            raise RuntimeError("Workstation is shutting down")
        LOG.info(
            "Starting Seppia model=%s context=%s profile=%s",
            model.alias,
            model.context,
            profile_name,
        )
        child = self.process = subprocess.Popen(
            args,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        probe = Client(f"http://127.0.0.1:{port}", key, 2)
        deadline = time.monotonic() + self.startup_timeout
        while child.poll() is None and time.monotonic() < deadline:
            if stopping is not None and stopping.is_set():
                self.stop()
                raise RuntimeError("Workstation is shutting down")
            try:
                catalog, _ = probe.request("/v1/models")
            except (OSError, ValueError):
                time.sleep(0.5)
                continue
            if any(row.get("id") == model.alias for row in catalog.get("data", [])):
                self.active, self.profile = model.storage_id, profile_name
                self.client = Client(probe.host, key, 600)
                return self.client
        code = child.poll()
        self.stop()
        raise RuntimeError(f"Seppia did not become ready (exit code {code})")


def select_profile(cache, model, host_id):
    tuned = cache.state.get(model.storage_id, {}).get("tuning") or {}
    if (
        tuned.get("host") == host_id
        and tuned.get("model_settings") == model.tuning_id
        and tuned.get("winner") in model.profiles
    ):
        return tuned["winner"]
    return model.default


def tune(cache, runtime, model, *, repeats, max_vram_mib=None, prompt_tokens=None):
    checkpoint = cache.ensure(model)
    trials = {}
    scores = []
    arguments = SimpleNamespace(
        backend="llama",
        model=model.alias,
        context=model.context,
        repeat=repeats,
        generated=64,
        prompt_tokens=prompt_tokens,
        batch=32,
    )
    for profile in model.profiles:
        try:
            with sample_gpu() as gpu:
                client = runtime.start(model, checkpoint, profile)
                if model.workload == "chat":
                    rows = list(bench_context(client, arguments))
                    quality = all(row["needle_found"] for row in rows)
                    comparable = [
                        row["wall_s"]
                        for row in rows
                        if row["phase"] == "context_cold_prompt"
                    ]
                else:
                    rows = list(bench_embed(client, arguments))
                    quality = all(row["sanity_passed"] for row in rows)
                    comparable = [row["wall_s"] for row in rows]
            peak = max(gpu["peak_mib"], default=None)
            fits = max_vram_mib is None or (peak is not None and peak <= max_vram_mib)
            median = statistics.median(comparable)
            trials[profile] = {
                "median_s": median,
                "peak_vram_mib": peak,
                "quality_passed": quality,
                "within_budget": fits,
                "trials": rows,
            }
            if quality and fits:
                scores.append(
                    (median, peak if peak is not None else float("inf"), profile)
                )
        except (OSError, ValueError, RuntimeError, KeyError) as error:
            trials[profile] = {"error": str(error)}
        finally:
            runtime.stop()
    result = {
        "host": runtime.host_id(),
        "model_settings": model.tuning_id,
        "winner": min(scores)[2] if scores else None,
        "prompt_tokens": prompt_tokens,
        "max_vram_mib": max_vram_mib,
        "profiles": trials,
    }
    if result["winner"]:
        cache.entry(model)["tuning"] = result
    cache.touch(model)
    return result
