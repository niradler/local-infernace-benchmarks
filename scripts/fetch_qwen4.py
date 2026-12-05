"""Fetch the pinned public IQ4_XS files with resumable HTTP ranges."""

import argparse
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen

BASE = "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/93903a4"
PREFIX = "UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS"
FILES = {
    f"{PREFIX}-00001-of-00002.gguf": (
        20516282464,
        "513d029c8c267ee07c9d6742dd9958629bb73d4046604524ce3a6734b813120c",
    ),
    f"{PREFIX}-00002-of-00002.gguf": (
        11520258240,
        "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4",
    ),
    "mmproj-F16.gguf": (
        899283200,
        "3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6",
    ),
}
CHUNK = 32 * 1024**2


def read_range(url, index, size):
    start = index * CHUNK
    end = min(start + CHUNK, size) - 1
    request = Request(
        url, headers={"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"}
    )
    for attempt in range(4):
        try:
            with urlopen(request, timeout=45) as response:
                expected = f"bytes {start}-{end}/{size}"
                if (
                    response.status != 206
                    or response.headers.get("Content-Range") != expected
                ):
                    raise OSError("unexpected HTTP range response")
                data = response.read(end - start + 2)
            if len(data) != end - start + 1:
                raise OSError("short range response")
            return data
        except (OSError, HTTPException):
            if attempt == 3:
                raise OSError(
                    f"range {start}-{end} failed after four attempts"
                ) from None
            time.sleep(2**attempt)


def verify(path, size, checksum):
    if path.stat().st_size != size:
        raise ValueError(f"Unexpected size for {path}")
    with path.open("rb") as file:
        actual = hashlib.file_digest(file, "sha256").hexdigest()
    if actual != checksum:
        raise ValueError(f"SHA-256 mismatch for {path}")


def partial_paths(target, checksum):
    partial = target.with_suffix(f".gguf.{checksum[:12]}.part")
    journal = partial.with_suffix(".ranges.json")
    return partial, journal, journal.with_suffix(".tmp")


def download(root, remote, workers, *, base=BASE, files=None):
    size, checksum = (FILES if files is None else files)[remote]
    target = root / remote
    if target.exists():
        verify(target, size, checksum)
        print(f"Verified {target.name}", flush=True)
        return

    target.parent.mkdir(parents=True, exist_ok=True)
    partial, journal, pending_journal = partial_paths(target, checksum)
    total = (size + CHUNK - 1) // CHUNK
    done = set()
    if partial.exists() and journal.exists() and partial.stat().st_size == size:
        done = set(json.loads(journal.read_text(encoding="utf-8")))
    remaining = iter(index for index in range(total) if index not in done)
    print(f"{target.name}: {len(done)}/{total} ranges complete", flush=True)
    mode = "r+b" if partial.exists() else "xb"
    with partial.open(mode) as file, ThreadPoolExecutor(max_workers=workers) as pool:
        file.truncate(size)
        pending = {}

        def queue_next():
            index = next(remaining, None)
            if index is not None:
                pending[pool.submit(read_range, f"{base}/{remote}", index, size)] = (
                    index
                )

        for _ in range(workers):
            queue_next()
        while pending:
            future = next(as_completed(pending))
            index = pending.pop(future)
            data = future.result()
            file.seek(index * CHUNK)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
            done.add(index)
            pending_journal.write_text(json.dumps(sorted(done)), encoding="utf-8")
            pending_journal.replace(journal)
            if len(done) % 16 == 0 or len(done) == total:
                print(f"{target.name}: {len(done)}/{total} ranges complete", flush=True)
            queue_next()

    verify(partial, size, checksum)
    if os.name == "nt" and not target.exists():
        try:
            partial.rename(target)
        except FileExistsError:
            verify(target, size, checksum)
    elif not target.exists():
        try:
            os.link(partial, target)
        except FileExistsError:
            verify(target, size, checksum)
    else:
        verify(target, size, checksum)
    print(f"Verified {target.name}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--workers", type=int, choices=range(1, 13), default=6, metavar="1-12"
    )
    parser.add_argument("--missing-shard-only", action="store_true")
    parser.add_argument("--vision", action="store_true")
    args = parser.parse_args()
    shards = (
        [f"{PREFIX}-00002-of-00002.gguf"]
        if args.missing_shard_only
        else list(FILES)[:2]
    )
    if args.vision:
        shards.append("mmproj-F16.gguf")
    # Separate Hugging Face cache files are safe. Concurrent instances of this script are unsupported.
    try:
        for remote in shards:
            download(args.directory, remote, args.workers)
    except (OSError, ValueError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
