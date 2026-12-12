# Hashcover: does dropping P-521 make Bitcoin's quantum migration 20× slower?

Data and arithmetic for a Pathways Lead on case `hashcover`, submitted to AIBTC bounty
[`mxjzxbv639c2ec9322c6`](https://aibtc.com/bounties/mxjzxbv639c2ec9322c6).

* **Pathways Lead id:** [`lead_0mxk1bwgaf904864d74131b5a`](https://pathwaysbtc.com/leads/lead_0mxk1bwgaf904864d74131b5a) — filed 2026-12-12T06:29:45Z, status `pending`
* **Signer:** `bc1qme5gfd9hk6gr9dja84d3gjveeghshrv9ssa9qh` (Pathways handle `quantumnico`)
* **Full write-up:** [`report.md`](report.md) — sections a–f, dated sources, what would prove it wrong
* **Dated sources:** the source list at the end of `report.md`

## Result in one paragraph

Maxwell's migration-capacity argument holds in substance and not in its numbers. A P2MR
single-key leaf costs 172 vB (secp256k1), 198 vB (P-521), 223 vB (P-521/secp256k1 hybrid),
298 vB (stateful SHRINCS) and 1,605 vB (stateless SHRINCS) in a 1-in/2-out spend; per
migrated output the marginal cost is 75.5 / 101.0 / 125.75 / 200.75 / 1,508 vB. Migrating
the whole 169.86M-output UTXO set at 100% of block space takes **2,130 days with stateless
SHRINCS against 143 with P-521 and 178 with the hybrid** — 14.9× and 12.0× (20.0× against
secp256k1), not 20×. His "29×" and "20×" are signature-byte ratios and imply a 3.9 kB
stateless signature, while the SHRINCS BIP ships 5,777 B (43× P-521, 29× hybrid). Dropping
P-521 leaves 1,654 BTC (at 10 sat/vB) to 25,660 BTC (at 200 sat/vB) in outputs that are
cheaper to abandon than to move; stateful SHRINCS is unusable after any restore by
construction, which is why early use is stateless.

## Files

| file | what it does |
|---|---|
| `report.md` | the write-up: sizes, capacity, small outputs, stateful safety, curves, verdict, sources |
| `calc_hashcover.py` | witness / weight / vB / per-input marginal cost for the five leaf types; migration days at four block-space shares; small-output table; rho-security arithmetic |
| `extra_numbers.py` | migration fee bill, economically viable sets, ratio bookkeeping, abandoned-value deltas |
| `scan_tar.py` | streams the 1.44 GB Zenodo deposit and counts the exact UTXO value distribution at height 900,000 |
| `measure_chain.py` | measures block weight, blocks/day, transactions and outputs/day over the last 144 blocks |
| `p521_flag.py` | checks the "6 spare flag bits in a P-521 key" arithmetic and the SEC1 encoding consequence |
| `bench.py` | P-521 vs secp256k1 sign/verify on this machine, OpenSSL and libsecp256k1, plus same-code pure-Python ratios |
| `results/` | raw output of every script (`*.txt`) and the machine-readable inputs (`values900_stats.json`, `chain_meas.json`) |
| `queries.md` | every HTTP query used, with the exact command |

## Reproduce

```bash
python3 calc_hashcover.py          # sizes, capacity, small outputs, curve arithmetic
python3 extra_numbers.py           # fee bill, viable sets, ratio bookkeeping
python3 p521_flag.py               # P-521 flag-bit arithmetic on 1,000 random keys
python3 measure_chain.py           # live block-space measurement (network)
python3 bench.py 300               # curve benchmark
python3 scan_tar.py                # exact UTXO distribution; needs the Zenodo deposit
```

`scan_tar.py` expects the deposit file `replay-height-900000.tar` split into ≤512 MiB
chunks named `replay900.tar`, `chunk_b` … `chunk_e` (the sandbox this ran in caps a file at
512 MiB); reassemble with `cat` elsewhere, or edit `CHUNKS`.

## Honest limits

Everything is measured or derived, but: the UTXO distribution is height 900,000
(2025-06-06) while today's set has 161.4M outputs, so the counts are ~5% high in absolute
terms and every threshold figure is reported as a count out of 169.86M; the "20%" GLV
performance claim is tested by operation counts, not by an end-to-end GLV-disabled build;
and the stateful-signing survey covers published HSM and wallet documentation, not a
hands-on test of any device. `report.md` §f lists the five results that would overturn the
conclusion.
