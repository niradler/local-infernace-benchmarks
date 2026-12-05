"""Preview or evict explicitly selected Hugging Face downloads in a Studio cache."""

import argparse
import json
import math
import os
import re
import time
from pathlib import Path

from scripts.benchmark import Client

REPO_ID = r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*"
DAY = 86400


def stale_downloads(cache, root, repo_ids, cutoff):
    for repo in sorted(cache.repos, key=lambda item: item.repo_id):
        if repo.repo_type != "model" or repo.repo_id not in repo_ids:
            continue
        expected = root / ("models--" + repo.repo_id.replace("/", "--"))
        if repo.repo_path.resolve() != expected:
            raise ValueError(
                f"Cache entry is outside the selected root: {repo.repo_id}"
            )
        timestamps = repo.last_accessed, repo.last_modified
        if repo.size_on_disk and all(
            math.isfinite(stamp) and 0 < stamp < cutoff for stamp in timestamps
        ):
            yield {
                "repo_id": repo.repo_id,
                "bytes": repo.size_on_disk,
                "last_file_activity": max(timestamps),
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache",
        required=True,
        type=Path,
        help="Studio's Hugging Face cache directory",
    )
    parser.add_argument(
        "--repo",
        required=True,
        action="append",
        help="Exact organization/model, repeatable",
    )
    parser.add_argument("--host", default="http://127.0.0.1:8888")
    parser.add_argument("--retention-days", type=int, default=90)
    parser.add_argument(
        "--apply", action="store_true", help="Ask Studio to evict eligible downloads"
    )
    parser.add_argument(
        "--access-times-enabled",
        action="store_true",
        help="Confirm the cache filesystem updates file access times",
    )
    args = parser.parse_args()
    if args.retention_days < 1 or any(
        not re.fullmatch(REPO_ID, repo) for repo in args.repo
    ):
        parser.error("Use a positive retention period and exact organization/model IDs")
    token = os.environ.get("STUDIO_RETENTION_API_KEY")
    if args.apply and (not token or not args.access_times_enabled):
        parser.error(
            "--apply requires STUDIO_RETENTION_API_KEY and --access-times-enabled"
        )
    try:
        from huggingface_hub import scan_cache_dir
    except ImportError:
        parser.error("Install huggingface_hub to inspect the cache")

    root = args.cache.resolve(strict=True)
    cutoff = time.time() - args.retention_days * DAY
    repo_ids = set(args.repo)
    candidates = list(stale_downloads(scan_cache_dir(root), root, repo_ids, cutoff))
    if not args.apply:
        print(json.dumps({"eviction_candidates": candidates}, indent=2))
        return

    client = Client(args.host, token, 30)
    failed = False
    for candidate in candidates:
        repo_id = candidate["repo_id"]
        current = stale_downloads(scan_cache_dir(root), root, {repo_id}, cutoff)
        if not next(current, None):
            continue
        try:
            repo_path = root / ("models--" + repo_id.replace("/", "--"))
            result, _ = client.request(
                "/api/models/delete-cached",
                {"repo_id": repo_id, "cache_path": str(repo_path)},
                method="DELETE",
            )
            print(json.dumps({"repo_id": repo_id, "status": result["status"]}))
        except (OSError, ValueError) as error:
            failed = True
            print(
                json.dumps(
                    {"repo_id": repo_id, "status": "skipped", "reason": str(error)}
                )
            )
    if not candidates:
        print(json.dumps({"eviction_candidates": []}))
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
