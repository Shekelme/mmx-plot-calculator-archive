# MMX Plot Calculator

A small Python 3 command-line utility that estimates how many MMX **HDD plots** of selected `k` sizes and compression level can fit on a mounted filesystem.

It runs `mmx_posbench`, reads the reported **HDD** plot sizes (not SSD sizes), and searches for a combination of plot sizes that uses the largest possible amount of currently available filesystem space without exceeding it.

## Features

- Supports `k29`, `k30`, `k31`, and `k32`.
- Choose any subset of those k-sizes.
- Choose the MMX compression level (`C`).
- Measures plot sizes by invoking your local `mmx_posbench`.
- Optimizes a mixed plot set, not just a single k-size.
- Uses the filesystem's currently available space.
- Does not create, move, or delete any files.

## Requirements

- Linux (or another system with Python 3 and a compatible `mmx_posbench` binary).
- Python 3.9 or newer.
- A working `mmx_posbench` executable built from the [MMX node project](https://github.com/madMAx43v3r/mmx-node).
- The target filesystem must already be mounted.

No third-party Python packages are required.

## Installation

```bash
git clone https://github.com/Shekelme/mmx-plot-calculator.git
cd mmx-plot-calculator
chmod +x mmx_plot_calc.py
```

Make sure `mmx_posbench` is available. If it is not in your `PATH`, provide its full path with `--posbench`.

## Usage

```bash
python3 mmx_plot_calc.py MOUNTPOINT -C COMPRESSION [OPTIONS]
```

### Example: use k29 through k31 with C10

```bash
python3 mmx_plot_calc.py /media/MMX-89M0A0E4F94G \
  --posbench /home/rabinovitch/mmx-node/build/tools/mmx_posbench \
  --compression 10 \
  --k-sizes 29,30,31
```

### Example: allow all k-sizes, including k32

```bash
python3 mmx_plot_calc.py /mnt/mmx -C 10 --k-sizes 29,30,31,32
```

### Example: use only k31 and k32 with C15

```bash
python3 mmx_plot_calc.py /mnt/mmx \
  --posbench /opt/mmx/build/tools/mmx_posbench \
  -C 15 \
  --k-sizes 31,32
```

### Example: change the desired maximum remainder

The default target is 5 GiB. Change it with `--max-remainder`:

```bash
python3 mmx_plot_calc.py /mnt/mmx -C 10 \
  --k-sizes 29,30,31 \
  --max-remainder 2
```

The utility always searches for the tightest fit it can find. `--max-remainder` changes the status threshold in the report; it does not deliberately leave that much space unused.

## Options

| Option | Description | Default |
|---|---|---|
| `MOUNTPOINT` | Mounted target filesystem | Required |
| `-C`, `--compression` | MMX compression level | Required |
| `--posbench` | Path to `mmx_posbench` | `mmx_posbench` in `PATH` |
| `--k-sizes` | Comma-separated selection from `29,30,31,32` | `29,30,31,32` |
| `--max-remainder` | Desired maximum free space, in GiB | `5` |

## How it works

1. Reads currently available bytes using the operating system's filesystem usage information.
2. Runs `mmx_posbench -k K -C C` once for every selected k-size.
3. Extracts the `Plot Size (HDD)` value in GiB. The SSD plot size is intentionally ignored.
4. Converts each size to whole MiB, rounding upward and adding 1 MiB per plot as a small allowance for the three-decimal display precision of `mmx_posbench`.
5. Solves an unbounded integer packing problem to maximize the total planned plot space without exceeding available space.
6. Prints the recommended count for each selected k-size and the estimated remaining space.

## Important notes

- The result is an estimate based on the sizes printed by `mmx_posbench`; it is not a guarantee of exact final file sizes.
- Before filling a production filesystem almost completely, create or inspect representative plots and compare their actual sizes (for example, with `du -B1`).
- Keep a practical operational margin if the filesystem will also contain logs, metadata, temporary files, or anything other than final plot files.
- The script only measures and calculates. It does not start plotting, transfer files, or modify the target filesystem.
- `--max-remainder` is a reporting threshold, not a safety reservation. The optimizer attempts to use as much space as possible.

## License

MIT. See [LICENSE](LICENSE).
