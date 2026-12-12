#!/usr/bin/env python3
"""Measure current Bitcoin block-space supply and demand, so the migration model
uses dated numbers instead of guesses.

1. Last DAYS*144 blocks from mempool.space /api/v1/blocks/<h> (15 blocks/request):
   block weight, tx_count, timestamps -> weight per block, tx per day, blocks per day.
2. Outputs per transaction from blockstream.info Esplora /api/block/<hash>/txs/<start>
   (25 full txs per request), for SAMPLE_BLOCKS blocks spread over the window.

Writes results/chain_meas.json.
"""
import json
import statistics
import urllib.request

UA = {"user-agent": "curl/8.5.0"}
OUT = "results/chain_meas.json"
DAYS = 1
SAMPLE_BLOCKS = 4


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def main():
    tip = get("https://mempool.space/api/blocks/tip/height")
    blocks = []
    h = tip
    while len(blocks) < DAYS * 144:
        batch = get(f"https://mempool.space/api/v1/blocks/{h}")
        batch = [b for b in batch if b["height"] <= h]
        blocks.extend(batch)
        h = batch[-1]["height"] - 1
        if h < tip - 400:
            break
    blocks = blocks[: DAYS * 144]
    span = blocks[0]["timestamp"] - blocks[-1]["timestamp"]
    weights = [b["weight"] for b in blocks]
    txs = [b["tx_count"] for b in blocks]

    # outputs per tx from a few blocks spread across the window
    vouts = []
    per_block = {}
    for i in range(SAMPLE_BLOCKS):
        b = blocks[int(i * (len(blocks) - 1) / max(1, SAMPLE_BLOCKS - 1))]
        try:
            txl = get(f"https://blockstream.info/api/block/{b['id']}/txs/0")
        except Exception as e:  # noqa: BLE001
            print("sample failed", b["height"], e)
            continue
        counts = [len(t["vout"]) for t in txl]
        per_block[b["height"]] = {"tx_sampled": len(counts), "vout_sum": sum(counts),
                                  "mean_vout": round(statistics.mean(counts), 3)}
        vouts.extend(counts)

    out = {
        "measured_at_utc": blocks[0]["timestamp"],
        "tip_height": tip,
        "blocks": len(blocks),
        "window_seconds": span,
        "blocks_per_day": round(len(blocks) * 86400 / span, 2),
        "mean_weight": round(statistics.mean(weights), 1),
        "median_weight": statistics.median(weights),
        "p10_weight": sorted(weights)[len(weights) // 10],
        "p90_weight": sorted(weights)[len(weights) * 9 // 10],
        "max_weight": max(weights),
        "weight_limit": 4_000_000,
        "tx_per_block_mean": round(statistics.mean(txs), 1),
        "tx_per_day": round(statistics.mean(txs) * len(blocks) * 86400 / span),
        "mean_vout": round(statistics.mean(vouts), 3) if vouts else None,
        "vout_samples": len(vouts),
        "vout_per_block": per_block,
        "outputs_per_day_est": round(statistics.mean(txs) * 86400 * len(blocks) / span
                                     * statistics.mean(vouts)) if vouts else None,
    }
    with open(OUT, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
