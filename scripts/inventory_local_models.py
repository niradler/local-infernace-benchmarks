"""Inventory local model weights without opening them or following linked directories."""

import argparse
import json
import os
import stat
from pathlib import Path

FORMATS = {".gguf", ".safetensors", ".ckpt", ".pt", ".pth", ".onnx", ".bin"}


def inventory(roots, minimum_bytes):
    files = {}
    errors = []

    def record_error(error):
        errors.append({"path": str(error.filename), "error": error.strerror})

    def scan_directory(path):
        try:
            entry = path.lstat()
        except OSError as error:
            record_error(error)
            return False
        attributes = getattr(entry, "st_file_attributes", 0)
        return not (
            stat.S_ISLNK(entry.st_mode)
            or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
        )

    for root in roots:
        for folder, directories, names in os.walk(root, onerror=record_error):
            parent = Path(folder)
            directories[:] = sorted(
                name
                for name in directories
                if not name.startswith(".") and scan_directory(parent / name)
            )
            for name in sorted(names):
                path = parent / name
                if path.suffix.lower() not in FORMATS:
                    continue
                try:
                    target = path.resolve()
                    if not target.is_relative_to(root) or not target.is_file():
                        continue
                    entry = target.stat()
                except OSError as error:
                    record_error(error)
                    continue
                if entry.st_size < minimum_bytes:
                    continue
                identity = (entry.st_dev, entry.st_ino) if entry.st_ino else path
                row = files.setdefault(identity, {"bytes": entry.st_size, "paths": []})
                if str(path) not in row["paths"]:
                    row["paths"].append(str(path))

    return {
        "physical_files": len(files),
        "bytes": sum(row["bytes"] for row in files.values()),
        "weights": sorted(files.values(), key=lambda row: row["paths"][0].casefold()),
        "errors": errors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+")
    parser.add_argument("--minimum-mib", type=int, default=16)
    args = parser.parse_args()
    if args.minimum_mib < 1 or any(not root.is_dir() for root in args.roots):
        parser.error("Provide existing model directories and a positive size limit")
    report = inventory(
        [root.resolve() for root in args.roots], args.minimum_mib * 2**20
    )
    print(json.dumps(report, indent=2))
    return bool(report["errors"])


if __name__ == "__main__":
    raise SystemExit(main())
