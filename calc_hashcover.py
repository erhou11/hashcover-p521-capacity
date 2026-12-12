#!/usr/bin/env python3
"""Hashcover case: sizes, ratios, migration capacity and small-output loss for
P2MR single-key leaves under the five signature options Maxwell compares.

Inputs
  results/values900_stats.json  exact UTXO value counts at block 900,000
                                (Zenodo 10.5281/zenodo.22922174, values.u64)
  results/chain_meas.json       measured block weight / tx / output counts, 2026-12-12

Chain-space conventions
  block = 4,000,000 WU = 1,000,000 vB; a P2MR output is 34 B (OP_2 PUSH32 <root>).
  Transaction for (a) and (c): 1 input, 2 outputs, stripped 137 B (see below).
  Migration for (b): batched spends, so the marginal cost of one more migrated UTXO
  is (41*4 + witness) WU -- the outpoint (36 B) + scriptSig length (1 B) + sequence (4 B)
  in the base, plus that input's witness.

Run: python3 calc_hashcover.py
"""
import json

BLOCK_WU = 4_000_000
BLOCK_VB = BLOCK_WU // 4
STRIPPED = 137          # version4 + incount1 + outpoint41 + outcount1 + 2*(8+1+34) + locktime4
MARKER = 2
DEPTH = 1               # 2-leaf tree: control block 1 + 32*1 = 33 B

P521_SIG = 67 + 66 + 1  # R (67, compressed) || s (66) || hash_type
K1_SIG = 64 + 1         # BIP-340 Schnorr || hash_type
P521_KEY = 67           # SEC1 compressed 0x02/0x03 || 66-byte X
K1_KEY = 33
SHR_KEY = 48            # SHRINCS public key (pk_seed || sl_root || sf_root)
SHR_SF = 548 + 1        # stateful signature, minimum size, + hash_type
SHR_SL = 5777 + 1       # stateless signature, fixed size, + hash_type
HYB_SIG = P521_SIG + K1_SIG
HYB_KEY = P521_KEY + K1_KEY

TYPES = [
    # name, key bytes (with any scheme/flag byte), signature bytes
    ("secp256k1 Schnorr", K1_KEY + 1, K1_SIG),
    ("P-521", P521_KEY, P521_SIG),
    ("P-521/secp256k1 hybrid", HYB_KEY, HYB_SIG),
    ("SHRINCS stateful", SHR_KEY + 1, SHR_SF),
    ("SHRINCS stateless", SHR_KEY + 1, SHR_SL),
]


def cs(n):
    return 1 if n < 0xFD else (3 if n <= 0xFFFF else 5)


def push(n):
    return 1 if n <= 75 else 2


def spend(key_len, sig_len):
    script = push(key_len) + key_len + 1            # push(key) OP_CHECKSIG
    ctrl = 1 + 32 * DEPTH
    items = [sig_len, script, ctrl]
    witness = cs(len(items)) + sum(cs(i) + i for i in items)
    weight = 4 * STRIPPED + MARKER + witness
    vb = -(-weight // 4)
    marginal_wu = 41 * 4 + witness
    return dict(key=key_len, sig=sig_len, script=script, ctrl=ctrl, witness=witness,
                weight=weight, vb=vb, marginal_wu=marginal_wu, marginal_vb=marginal_wu / 4)


def p2tr_keypath():
    witness = cs(1) + cs(64) + 64
    weight = 4 * STRIPPED + MARKER + witness
    return dict(vb=-(-weight // 4), weight=weight, marginal_wu=41 * 4 + witness)


def sizes():
    rows = []
    base = p2tr_keypath()
    k1 = spend(*TYPES[0][1:])
    for name, k, s in TYPES:
        r = spend(k, s)
        rows.append(dict(name=name, **r))
    return rows, base, k1


def load_json(p):
    with open(p) as f:
        return json.load(f)


def main():
    rows, p2tr, k1 = sizes()
    st = load_json("results/values900_stats.json")
    ch = load_json("results/chain_meas.json")
    thr = {t["sats"]: t for t in st["thresholds"]}
    n900 = st["count_positive_utxos"]
    supply = st["total_sats"]
    n_now = 161_373_458           # bitcoinstats.io, block 979,763, 2026-12-12 05:49:59Z
    scale = n_now / n900
    vb_day = ch["blocks_per_day"] * BLOCK_VB

    print("== (a) single-key P2MR leaf, 1-in/2-out, depth-1 (2-leaf) tree ==")
    print(f"reference P2TR key path: {p2tr['vb']} vB")
    print(f"{'type':26} {'key':>4} {'sig':>6} {'witness':>8} {'weight':>7} {'vB':>6} "
          f"{'x k1 vB':>8} {'x k1 sig':>9} {'marg vB/in':>11} {'x k1 marg':>10}")
    for r in rows:
        print(f"{r['name']:26} {r['key']:>4} {r['sig']:>6} {r['witness']:>8} "
              f"{r['weight']:>7} {r['vb']:>6} {r['vb']/k1['vb']:>7.2f}x "
              f"{r['sig']/k1['sig']:>8.2f}x {r['marginal_vb']:>11.2f} "
              f"{r['marginal_vb']/k1['marginal_vb']:>9.2f}x")

    # ---- (b) migration capacity -------------------------------------------------
    print("\n== (b) migration of the UTXO set at a fixed share of block space ==")
    print(f"UTXO set: {n900:,} positive outputs at height 900,000, {supply/1e8:,.2f} BTC "
          f"(Zenodo deposit); {n_now:,} at height 979,763 (2026-12-12)")
    print(f"measured block space: {ch['blocks_per_day']} blocks/day x 1,000,000 vB "
          f"= {vb_day/1e6:.2f}M vB/day (protocol 144 blocks/day = 144M vB)")

    mixes = [("no P-521 (stateless SHRINCS)", "SHRINCS stateless"),
             ("P-521 available", "P-521"),
             ("P-521/secp256k1 hybrid", "P-521/secp256k1 hybrid")]
    by_name = {r["name"]: r for r in rows}

    sets = [
        ("all positive UTXOs", n900),
        (">= 1,000 sats", n900 - thr[1000]["utxos_below"]),
        (">= 10,000 sats", n900 - thr[10000]["utxos_below"]),
        (">= 100,000 sats", n900 - thr[100000]["utxos_below"]),
    ]
    print(f"\n{'migration set':22} {'outputs':>12} {'% of value':>10} | "
          + " | ".join(f"{m[0]:>28}" for m in mixes))
    print(f"{'':22} {'':>12} {'':>10} | " + " | ".join(f"{'days @ 100/50/25/10%':>28}" for m in mixes))
    for label, n in sets:
        # value share of the set
        if label == "all positive UTXOs":
            vshare = 100.0
        else:
            t = int(label.split()[1].replace(",", ""))
            vshare = 100 - thr[t]["pct_value_below"]
        cells = []
        for _, tname in mixes:
            r = by_name[tname]
            vb_total = n * r["marginal_vb"]
            cells.append(" ".join(f"{vb_total/(vb_day*s):,.0f}" for s in (1.0, .5, .25, .1)))
        print(f"{label:22} {n:>12,} {vshare:>9.3f}% | " + " | ".join(f"{c:>28}" for c in cells))

    print("\nratio of days, stateless vs the other two mixes (same set, same share):")
    for label, n in sets:
        sl = n * by_name["SHRINCS stateless"]["marginal_vb"]
        p5 = n * by_name["P-521"]["marginal_vb"]
        hy = n * by_name["P-521/secp256k1 hybrid"]["marginal_vb"]
        k1v = n * k1["marginal_vb"]
        print(f"  {label:22} stateless/P-521 {sl/p5:5.2f}x  stateless/hybrid {sl/hy:5.2f}x  "
              f"stateless/secp256k1 {sl/k1v:5.2f}x  P-521/secp256k1 {p5/k1v:4.2f}x  "
              f"hybrid/secp256k1 {hy/k1v:4.2f}x")

    # ongoing volume crowding out migration
    print("\nongoing volume: extra block space if daily outputs use stateless SHRINCS")
    outs = ch["outputs_per_day_est"]
    for share in (0.1, 0.3, 1.0):
        n_out = outs * share
        sl_wu = n_out * by_name["SHRINCS stateless"]["marginal_wu"]
        p5_wu = n_out * by_name["P-521"]["marginal_wu"]
        print(f"  {share*100:4.0f}% of {outs:,} outputs/day = {n_out:,.0f} spends: "
              f"stateless {sl_wu/(BLOCK_WU*ch['blocks_per_day']):5.2f} of a day's block space, "
              f"P-521 {p5_wu/(BLOCK_WU*ch['blocks_per_day']):5.2f}")

    # ---- (c) small outputs -------------------------------------------------------
    print("\n== (c) UTXOs whose migration fee exceeds their value (exact counts, h=900,000) ==")
    print(f"{'type':26} {'vB':>5} | " + " | ".join(f"{f:>6} sat/vB" for f in (10, 50, 200)))
    for r in rows:
        cells = []
        for f in (10, 50, 200):
            fee = r["vb"] * f
            hit = [t for t in sorted(thr) if t <= fee][-1] if fee >= min(thr) else None
            if hit is None:
                cells.append("n/a")
            else:
                c = thr[hit]
                cells.append(f"{c['utxos_below']/1e6:5.1f}M")
        print(f"{r['name']:26} {r['vb']:>5} | " + " | ".join(f"{c:>10}" for c in cells))
    print("\ndetail at the exact fee thresholds (UTXOs / BTC / % of supply):")
    for r in rows:
        for f in (10, 50, 200):
            fee = r["vb"] * f
            hit = [t for t in sorted(thr) if t <= fee][-1] if fee >= min(thr) else None
            if hit is None:
                continue
            c = thr[hit]
            print(f"  {r['name']:26} @{f:>3} sat/vB fee {fee:>7,} sats -> below {hit:>7,} sats: "
                  f"{c['utxos_below']:>11,} UTXOs, {c['sats_below']/1e8:>9,.3f} BTC "
                  f"({c['pct_value_below']:.4f}% of supply)")

    # ---- (e) P-521 encoding arithmetic -------------------------------------------
    print("\n== (e) P-521 opt-in flag bits ==")
    bits = 66 * 8
    print(f"66-byte X field = {bits} bits; X < 2^521 so {bits - 521} top bits are always 0; "
          f"one kept as the y-sign bit leaves {bits - 521 - 1} flag bits")
    print(f"p = 2^521 - 1 = {2**521 - 1} (prime); p mod 8 = {(2**521-1) % 8}, "
          f"p mod 4 = {(2**521-1) % 4}; 521 mod 8 = {521 % 8}")

    # rho security with automorphisms (Duursma-Gaudry-Morain; Galbraith-Lin-Scott)
    import math
    print("\nrho cost with automorphisms: j=0 curves (b=7) admit order-6 automorphisms, "
          "speedup sqrt(6), i.e. log2(6)/2 = %.2f bits" % (math.log2(6) / 2))
    for name, nbits, fam in [("secp256k1", 256, "j=0"), ("secp384k1 (finney)", 384, "j=0"),
                             ("P-384", 384, "random"), ("P-521", 521, "random")]:
        loss = math.log2(6) / 2 if fam == "j=0" else math.log2(2) / 2
        print(f"  {name:18} {nbits}-bit, {fam:6}: rho {nbits/2:6.1f} bits -> "
              f"{nbits/2 - loss:6.2f} bits after the automorphism speedup")


if __name__ == "__main__":
    main()
