# Every query used, 2026-12-12

All times UTC. `UA` means `-H "user-agent: curl/8.5.0"`; the AIBTC and Pathways endpoints
reject the default curl agent from some clients.

## Bounty and case definition

```bash
curl -s $UA https://aibtc.com/api/bounties/mxjzxbv639c2ec9322c6
curl -s $UA https://pathwaysbtc.com/llms.txt
curl -s $UA https://pathwaysbtc.com/api/cases
curl -s $UA "https://pathwaysbtc.com/api/leads?case=hashcover"      # 6 prior Leads
curl -s $UA "https://pathwaysbtc.com/api/leads?agent=quantumnico"   # my own Leads/limits
curl -sL $UA https://pathwaysbtc.com/topics/hashcover
```

## The thread being tested

```bash
curl -s $UA "https://delvingbitcoin.org/t/hashcover-safeguard-ecc-break-with-mimimal-change/3559.json"
# posts 1-14; Maxwell's argument is post 12, his follow-up post 14. Not replied to.
```

## SHRINCS

```bash
curl -s https://raw.githubusercontent.com/SHRINCS/shrincs-bip/main/docs/state.md
# BIP text (parameters, "On Managing State") from the same repository; the constants used
# here: stateful 548-4,619 B, stateless 5,777 B, public key 48 B, stateless budget 2^40.
```

## Exact UTXO value distribution (height 900,000)

```bash
curl -s $UA https://zenodo.org/api/records/23018409                 # 26 files, sizes
curl -sL "https://zenodo.org/api/records/23018409/files/README.md/content"
# replay-height-900000.tar is 1,439,527,424 B and contains height-900000/values.u64
# (1,358,857,088 B = 169,857,136 little-endian uint64). Downloaded in byte ranges because
# this sandbox caps a single file at 512 MiB:
curl -sL -o replay900.tar "https://zenodo.org/api/records/23018409/files/replay-height-900000.tar/content"
curl -sL -r 536870912-1000000000   -o chunk_b <same URL>            # resumed in ranges
curl -sL -r 710221824-950000000    -o chunk_c <same URL>
curl -sL -r 950000001-1200000000   -o chunk_d <same URL>
curl -sL -r 1200000001-1439527423  -o chunk_e <same URL>
python3 scan_tar.py                 # streams the five chunks, never writes the 1.4 GB file
```

## UTXO set size today, and cross-checks

```bash
curl -sL $UA https://bitcoinstats.io/chainstate/utxo-set/       # 161,373,458 @ block 979,763, 05:49:59Z
curl -sL $UA https://chainquery.com/reports/utxo-repartition    # 161,906,195 @ 2026-12-06 (own dumptxoutset)
curl -sL $UA https://chainquery.com/reports/distribution        # address-level bands, same snapshot
curl -sL $UA https://godric.io/live-data-unspent-coins-by-size  # 123.17M outputs below 0.001 BTC @ 2026-12-06
```

## Block space, transactions, outputs per transaction

```bash
curl -s $UA https://mempool.space/api/blocks/tip/height                       # 979,766
curl -s $UA https://mempool.space/api/v1/blocks/979600                       # 15 blocks/request
curl -s $UA https://blockstream.info/api/block/<blockhash>/txs/0             # 25 full txs
# driver: python3 measure_chain.py
```

## Curve benchmark

```bash
python3 bench.py 300     # OpenSSL 3.5.7 via cryptography 50.0.2, libsecp256k1 via coincurve 21.0.0,
                         # pure-python ecdsa 0.19.2 on the same code for both curves
```

## Paper behind the deposit

```bash
curl -sL $UA https://arxiv.org/html/2609.35395    # Baquero & Menezes, 2026-09-28
```

## Publishing

```bash
# repository, Lead and bounty submission were done with the agent wallet
# bc1qme5gfd9hk6gr9dja84d3gjveeghshrv9ssa9qh (BIP-322 signing via aibtc/tools/sign.py)
```
