#!/usr/bin/env python3
"""Find a space-efficient mix of MMX HDD plots for a filesystem."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from decimal import Decimal, ROUND_CEILING
from pathlib import Path

MIB = 1024 ** 2
GIB = 1024 ** 3
DEFAULT_K_SIZES = "29,30,31,32"


def parse_k_sizes(value: str) -> list[int]:
    try:
        values = sorted({int(item.strip()) for item in value.split(",") if item.strip()})
    except ValueError as exc:
        raise argparse.ArgumentTypeError("k-sizes must be comma-separated integers") from exc
    if not values or any(k not in range(29, 33) for k in values):
        raise argparse.ArgumentTypeError("Choose one or more k-sizes from 29, 30, 31, 32")
    return values


def resolve_binary(value: str) -> str:
    expanded = str(Path(value).expanduser())
    if "/" in expanded:
        path = Path(expanded).resolve()
        if path.is_file() and path.stat().st_mode & 0o111:
            return str(path)
        raise FileNotFoundError(f"mmx_posbench is not an executable file: {path}")
    found = shutil.which(expanded)
    if not found:
        raise FileNotFoundError(f"Cannot find {value!r} in PATH; pass --posbench /path/to/mmx_posbench")
    return found


def measure_hdd_plot_size(binary: str, k: int, compression: int) -> Decimal:
    command = [binary, "-k", str(k), "-C", str(compression)]
    print(f"Running: {' '.join(command)}", flush=True)
    completed = subprocess.run(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, check=False
    )
    if completed.returncode:
        raise RuntimeError(
            f"mmx_posbench failed for k{k} (exit {completed.returncode}):\n{completed.stdout}"
        )

    match = re.search(
        r"Plot Size \(HDD\):\s*[\d.]+\s*GB\s*/\s*([\d.]+)\s*GiB",
        completed.stdout,
    )
    if not match:
        raise RuntimeError(
            f"Could not parse the HDD plot size for k{k}. Full output:\n{completed.stdout}"
        )
    return Decimal(match.group(1))


def solve_unbounded_knapsack(
    available_bytes: int, plot_sizes_gib: dict[int, Decimal]
) -> tuple[dict[int, int], int]:
    """Maximize used whole MiB; conservatively round every plot size upward.

    mmx_posbench prints GiB to three decimal places. One extra MiB is added
    after rounding to account for that display precision.
    """
    sizes_mib: dict[int, int] = {}
    for k, size_gib in plot_sizes_gib.items():
        raw_mib = size_gib * Decimal(GIB) / Decimal(MIB)
        sizes_mib[k] = int(raw_mib.to_integral_value(rounding=ROUND_CEILING)) + 1

    capacity_mib = available_bytes // MIB
    # parent[used] is the k-size of the last plot in one valid combination.
    # 255 = unreachable; 254 = initial state.
    parent = bytearray([255]) * (capacity_mib + 1)
    parent[0] = 254

    for k in sorted(sizes_mib):
        step = sizes_mib[k]
        for used in range(step, capacity_mib + 1):
            if parent[used] == 255 and parent[used - step] != 255:
                parent[used] = k

    best = capacity_mib
    while best and parent[best] == 255:
        best -= 1

    counts = {k: 0 for k in sizes_mib}
    cursor = best
    while cursor:
        k = parent[cursor]
        if k not in sizes_mib:
            raise RuntimeError("Internal error while reconstructing the plot combination")
        counts[k] += 1
        cursor -= sizes_mib[k]

    return counts, best * MIB


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Calculate an MMX HDD plot mix that fills a filesystem as closely as possible."
    )
    parser.add_argument("mountpoint", help="Mounted target filesystem")
    parser.add_argument(
        "--posbench", default="mmx_posbench",
        help="Path to mmx_posbench (default: search PATH)"
    )
    parser.add_argument(
        "-C", "--compression", required=True, type=int,
        help="MMX compression level, e.g. 10, 15, 20"
    )
    parser.add_argument(
        "--k-sizes", type=parse_k_sizes, default=parse_k_sizes(DEFAULT_K_SIZES),
        metavar="LIST",
        help="Comma-separated k-sizes to consider (default: 29,30,31,32); "
             "example: --k-sizes 29,30,31"
    )
    parser.add_argument(
        "--max-remainder", type=Decimal, default=Decimal("5"),
        help="Desired maximum free space in GiB (default: 5); used for status reporting"
    )
    args = parser.parse_args()

    mountpoint = Path(args.mountpoint).expanduser().resolve()
    if not mountpoint.is_dir():
        raise FileNotFoundError(f"Mount point does not exist: {mountpoint}")
    if args.compression < 0:
        parser.error("compression level cannot be negative")
    if args.max_remainder < 0:
        parser.error("--max-remainder cannot be negative")

    binary = resolve_binary(args.posbench)
    disk = shutil.disk_usage(mountpoint)
    free_bytes = disk.free

    print("\nMMX HDD plot calculator")
    print(f"Target:             {mountpoint}")
    print(f"Available:          {free_bytes / GIB:,.3f} GiB")
    print(f"Compression:        C{args.compression}")
    print(f"Selected k-sizes:   {', '.join('k' + str(k) for k in args.k_sizes)}")
    print(f"Target free space:  <= {args.max_remainder} GiB\n")

    measured: dict[int, Decimal] = {}
    for k in args.k_sizes:
        measured[k] = measure_hdd_plot_size(binary, k, args.compression)
        print(f"  k{k} C{args.compression}: {measured[k]} GiB (HDD)")

    counts, conservative_used = solve_unbounded_knapsack(free_bytes, measured)
    remainder = free_bytes - conservative_used

    print("\nRecommended combination:")
    total_plots = 0
    nominal_used_gib = Decimal(0)
    for k in sorted(counts, reverse=True):
        count = counts[k]
        if count:
            total_plots += count
            nominal = measured[k] * count
            nominal_used_gib += nominal
            print(f"  k{k} C{args.compression}: {count:>5} plots  "
                  f"(nominal {nominal:,.3f} GiB)")

    remainder_gib = Decimal(remainder) / Decimal(GIB)
    print(f"\nTotal plots:                {total_plots}")
    print(f"Nominal plot data:          {nominal_used_gib:,.3f} GiB")
    print(f"Conservative planned use:   {conservative_used / GIB:,.3f} GiB")
    print(f"Estimated free space left:  {remainder_gib:,.3f} GiB")

    if remainder_gib <= args.max_remainder:
        print("Status:                     within the requested free-space limit")
    else:
        print("Status:                     above the requested free-space limit")

    print(
        "\nCaution: mmx_posbench reports rounded estimates, not guaranteed final "
        "file sizes. The planner rounds each plot upward and adds 1 MiB per plot, "
        "but you should verify actual plot sizes before filling a filesystem "
        "to a very small remainder. The calculation uses filesystem-available "
        "bytes reported by the OS; it does not create, move, or delete plots."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(1)
