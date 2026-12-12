#!/usr/bin/env python3
"""Stream the Zenodo deposit `replay-height-900000.tar` (1,439,527,424 B, split into
<=512 MiB chunk files because of a per-file size limit) and compute, in one pass,
the exact UTXO value distribution at block height 900,000 (2025-06-06).

Source: Baquero & Menezes, "Bitcoin UTXO Values Are Heavy-Tailed but Not Power-Law
Distributed", Zenodo DOI 10.5281/zenodo.22922174, file replay-height-900000.tar,
member values.u64 (one little-endian uint64 per live UTXO with positive value).

Outputs results/values900_stats.json with:
  - count, total sats, min, max
  - exact counts and sums below every threshold in THRESHOLDS
  - a log-spaced histogram (10 bins per decade, 1..1e9 sats) for the table

Run: python3 scan_tar.py
"""
import json
import os
import sys

import numpy as np

CHUNKS = ["replay900.tar", "chunk_b", "chunk_c", "chunk_d", "chunk_e"]
BLOCK = 512
TARGET = "values.u64"

THRESHOLDS = [
    294, 546, 1000, 1500, 1720, 1980, 2000, 2980, 3000, 3480, 3500, 5000,
    2230, 8600, 9900, 10000, 11150, 14900, 16050, 17400, 20000, 34400, 39600, 44600, 50000, 59600,
    69600, 80250, 100000, 321000, 1000000,
]

# 10 bins per decade from 1 to 1e9 satoshis
HIST_EDGES = np.logspace(0, 9, 91)


class Reader:
    """Sequential reader over a list of files that are byte ranges of one file."""

    def __init__(self, paths):
        self.paths = list(paths)
        self.i = 0
        self.fh = None

    def _open_next(self):
        if self.fh:
            self.fh.close()
        if self.i >= len(self.paths):
            return False
        self.fh = open(self.paths[self.i], "rb")
        self.i += 1
        return True

    def read(self, n):
        out = bytearray()
        while len(out) < n:
            if self.fh is None:
                if not self._open_next():
                    break
            b = self.fh.read(n - len(out))
            if not b:
                if not self._open_next():
                    break
            else:
                out += b
        return bytes(out)

    def read_into(self, sink, n):
        """Read n bytes, pass them to sink(bytes) in slices."""
        left = n
        while left > 0:
            take = min(left, 64 * 1024 * 1024)
            b = self.read(take)
            if not b:
                raise EOFError(f"unexpected EOF, {left} bytes short")
            sink(b)
            left -= len(b)


def parse_oct(b):
    s = b.split(b"\0")[0].strip()
    return int(s, 8) if s else 0


def main():
    r = Reader(CHUNKS)
    counts = {t: 0 for t in THRESHOLDS}
    sums = {t: 0 for t in THRESHOLDS}
    hist = np.zeros(len(HIST_EDGES) - 1, dtype=np.int64)
    total_n = 0
    total_v = 0
    vmin = None
    vmax = 0
    found = False

    def sink(b):
        nonlocal total_n, total_v, vmin, vmax
        arr = np.frombuffer(b, dtype="<u8")
        total_n += arr.size
        total_v += int(arr.sum(dtype=np.uint64))
        mn = int(arr.min())
        vmin = mn if vmin is None else min(vmin, mn)
        vmax = max(vmax, int(arr.max()))
        hist.__iadd__(np.histogram(arr, bins=HIST_EDGES)[0])
        for t in THRESHOLDS:
            m = arr < t
            counts[t] += int(m.sum())
            if m.any():
                sums[t] += int(arr[m].sum(dtype=np.uint64))

    while True:
        hdr = r.read(BLOCK)
        if len(hdr) < BLOCK:
            break
        if hdr == b"\0" * BLOCK:
            hdr2 = r.read(BLOCK)
            if hdr2 == b"\0" * BLOCK:
                break
            continue
        name = hdr[:100].split(b"\0")[0].decode("utf-8", "replace")
        size = parse_oct(hdr[124:136])
        typeflag = hdr[156:157]
        print(f"member {name!r} size={size} type={typeflag!r}", flush=True)
        if name.endswith(TARGET):
            found = True
            r.read_into(sink, size)
        elif name.endswith(('.json',)):
            data = r.read(size + ((-size) % BLOCK))
            os.makedirs('results/raw', exist_ok=True)
            with open('results/raw/' + os.path.basename(name), 'wb') as f:
                f.write(data[:size])
        else:
            # skip the member's data plus padding
            pad = (-size) % BLOCK
            left = size + pad
            while left > 0:
                b = r.read(min(left, 32 * 1024 * 1024))
                if not b:
                    raise EOFError("EOF while skipping")
                left -= len(b)
        if found:
            break  # values.u64 is all we need

    if not found:
        sys.exit("values.u64 not found")

    out = {
        "source": "Zenodo 10.5281/zenodo.22922174 :: replay-height-900000.tar :: values.u64",
        "count_positive_utxos": total_n,
        "total_sats": total_v,
        "min_sats": vmin,
        "max_sats": vmax,
        "thresholds": [
            {"sats": t, "utxos_below": counts[t], "sats_below": sums[t],
             "pct_utxos_below": round(100 * counts[t] / total_n, 3),
             "pct_value_below": round(100 * sums[t] / total_v, 4)}
            for t in THRESHOLDS
        ],
        "hist_edges": [round(float(x), 3) for x in HIST_EDGES],
        "hist_counts": [int(x) for x in hist],
    }
    os.makedirs("results", exist_ok=True)
    with open("results/values900_stats.json", "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ("hist_edges", "hist_counts", "thresholds")}, indent=1))
    for row in out["thresholds"]:
        print(row)


if __name__ == "__main__":
    main()
