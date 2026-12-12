#!/usr/bin/env python3
"""Extra numbers for the report: fee cost of a full migration, viable sets,
and the '20x' ratio bookkeeping. Reads results/*.json, prints Markdown rows."""
import json

BLOCK_VB = 1_000_000
st = json.load(open("results/values900_stats.json"))
ch = json.load(open("results/chain_meas.json"))
thr = {t["sats"]: t for t in st["thresholds"]}
N = st["count_positive_utxos"]
SUPPLY = st["total_sats"]
vb_day = ch["blocks_per_day"] * BLOCK_VB

# marginal vB per migrated input, from calc_hashcover.py
MARG = {"secp256k1": 75.5, "P-521": 101.0, "hybrid (P-521+secp256k1)": 125.75,
        "SHRINCS stateful": 200.75, "SHRINCS stateless": 1508.0}
FULL = {"secp256k1": 172, "P-521": 198, "hybrid (P-521+secp256k1)": 223,
        "SHRINCS stateful": 298, "SHRINCS stateless": 1605}

print("== full-migration fee bill (all 169,857,136 outputs, batched inputs) ==")
for k, m in MARG.items():
    for f in (10, 50):
        sats = N * m * f
        print(f"  {k:28} {m:7.2f} vB/in @ {f:>2} sat/vB -> {sats/1e8:>10,.0f} BTC "
              f"({100*sats/SUPPLY:6.3f}% of the 19,874,782 BTC in the set)")

print("\n== economically viable set at 10 sat/vB, and time to migrate it ==")
for k in MARG:
    fee = FULL[k] * 10
    below = [t for t in sorted(thr) if t <= fee][-1]
    cant = thr[below]["utxos_below"]
    can = N - cant
    print(f"  {k:28} fee {fee:>6,} sats/input -> cannot afford {cant/1e6:5.1f}M "
          f"({100*cant/N:4.1f}%), can move {can/1e6:5.1f}M; days @50% share "
          f"{can*MARG[k]/(vb_day*0.5):7,.0f}")

print("\n== ratio bookkeeping for Maxwell's numbers ==")
sig = {"secp256k1": 65, "P-521": 134, "hybrid": 199, "stateful": 549, "stateless": 5778}
print(f"  signature bytes: stateless/P-521 {sig['stateless']/sig['P-521']:.1f}x, "
      f"stateless/hybrid {sig['stateless']/sig['hybrid']:.1f}x")
print(f"  implied stateless size that would make his pair exact: "
      f"{29*sig['P-521']:.0f} B (29 x P-521) / {20*sig['hybrid']:.0f} B (20 x hybrid)")
print(f"  per-input block space (batched): stateless/secp256k1 "
      f"{MARG['SHRINCS stateless']/MARG['secp256k1']:.1f}x, stateless/P-521 "
      f"{MARG['SHRINCS stateless']/MARG['P-521']:.1f}x, stateless/hybrid "
      f"{MARG['SHRINCS stateless']/MARG['hybrid (P-521+secp256k1)']:.1f}x")
print(f"  whole-spend vB (1-in/2-out): stateless/P-521 "
      f"{FULL['SHRINCS stateless']/FULL['P-521']:.1f}x, stateless/hybrid "
      f"{FULL['SHRINCS stateless']/FULL['hybrid (P-521+secp256k1)']:.1f}x")

print("\n== what dropping P-521 costs in abandoned outputs (exact, h=900,000) ==")
for f in (10, 50, 200):
    a = thr[[t for t in sorted(thr) if t <= FULL['P-521']*f][-1]]
    b = thr[[t for t in sorted(thr) if t <= FULL['SHRINCS stateless']*f][-1]]
    print(f"  {f:>3} sat/vB: P-521 abandons {a['utxos_below']/1e6:5.1f}M outputs / "
          f"{a['sats_below']/1e8:8,.1f} BTC; stateless abandons "
          f"{b['utxos_below']/1e6:5.1f}M / {b['sats_below']/1e8:8,.1f} BTC; "
          f"difference {b['sats_below']/1e8 - a['sats_below']/1e8:8,.1f} BTC")
