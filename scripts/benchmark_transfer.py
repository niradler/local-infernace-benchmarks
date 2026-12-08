"""Measure pageable/pinned H2D copies and double-buffered copy/GEMM overlap.

Requires an existing CUDA-enabled PyTorch environment. Results describe this
synthetic pipeline; they do not establish an inference-engine speedup.
"""

import argparse
import json
import statistics
import time
from pathlib import Path

import torch


def transfer_trial(source, destination, repeats):
    torch.cuda.synchronize()
    started = time.perf_counter()
    for _ in range(repeats):
        destination.copy_(source, non_blocking=True)
    torch.cuda.synchronize()
    return time.perf_counter() - started


def pipeline(weights, activation, buffers, outputs, overlap):
    compute = torch.cuda.Stream()
    transfer = torch.cuda.Stream() if overlap else compute
    copied = [torch.cuda.Event() for _ in weights]
    finished = [torch.cuda.Event() for _ in weights]
    start = torch.cuda.Event(enable_timing=True)
    stop = torch.cuda.Event(enable_timing=True)
    start.record()
    compute.wait_event(start)
    transfer.wait_event(start)
    for index, weight in enumerate(weights):
        with torch.cuda.stream(transfer):
            if index >= 2:
                transfer.wait_event(finished[index - 2])
            buffers[index % 2].copy_(weight, non_blocking=True)
            copied[index].record()
        with torch.cuda.stream(compute):
            compute.wait_event(copied[index])
            torch.mm(activation, buffers[index % 2], out=outputs[index])
            finished[index].record()
    stop.record(compute)
    stop.synchronize()
    return start.elapsed_time(stop)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not torch.cuda.is_available():
        parser.error("An existing CUDA-enabled PyTorch installation is required")
    torch.manual_seed(2741)
    pageable = torch.randn(64 * 1024 * 1024, dtype=torch.float16)
    pinned = pageable.pin_memory()
    destination = torch.empty_like(pageable, device="cuda")
    sources = {"pageable": pageable, "pinned": pinned}
    samples = {name: [] for name in sources}
    for source in sources.values():
        transfer_trial(source, destination, 3)
        if not torch.equal(source, destination.cpu()):
            raise ValueError("Host-to-device copy failed equality check")
    for turn in range(12):
        order = list(sources) if turn % 2 == 0 else list(reversed(sources))
        for name in order:
            seconds = transfer_trial(sources[name], destination, 8)
            samples[name].append(seconds)
    copies = {
        name: {
            "bytes_per_copy": pageable.nbytes,
            "copies_per_sample": 8,
            "seconds": values,
            "median_GB_s": pageable.nbytes * 8 / statistics.median(values) / 1e9,
            "bit_exact": True,
        }
        for name, values in samples.items()
    }
    weights = [
        torch.randn(2048, 2048, dtype=torch.float16).pin_memory() for _ in range(12)
    ]
    buffers = [torch.empty_like(weights[0], device="cuda") for _ in range(2)]
    rows = []
    for tokens in (1, 64, 512):
        activation = torch.randn(tokens, 2048, device="cuda", dtype=torch.float16)
        outputs = [
            torch.empty(tokens, 2048, device="cuda", dtype=torch.float16)
            for _ in weights
        ]
        pipeline(weights, activation, buffers, outputs, False)
        expected = [output.clone() for output in outputs]
        pipeline(weights, activation, buffers, outputs, True)
        if not all(torch.equal(a, b) for a, b in zip(expected, outputs, strict=True)):
            raise ValueError("Pipeline schedules changed results")
        durations = {"serial": [], "overlap": []}
        for turn in range(12):
            order = list(durations) if turn % 2 == 0 else list(reversed(durations))
            for name in order:
                durations[name].append(
                    pipeline(weights, activation, buffers, outputs, name == "overlap")
                )
        rows.append(
            {
                "tokens": tokens,
                "upload_bytes": sum(w.nbytes for w in weights),
                "samples_ms": durations,
                "medians_ms": {k: statistics.median(v) for k, v in durations.items()},
                "bit_exact": True,
            }
        )
    report = {
        "gpu": torch.cuda.get_device_name(),
        "torch": torch.__version__,
        "seed": 2741,
        "copy": copies,
        "pipeline": rows,
        "limitation": "Synthetic copy/GEMM pipeline; no inference speedup is established.",
    }
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
