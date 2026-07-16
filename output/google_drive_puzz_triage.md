# Google Drive folder triage — `puzz`

**Source:** [Google Drive folder `1yCdyI4a2xUF6M8A4E67nQfs6qFbGKi6E`](https://drive.google.com/drive/folders/1yCdyI4a2xUF6M8A4E67nQfs6qFbGKi6E?usp=sharing)  
**Verdict:** No recoverable private keys. Pattern-extrapolation “predictions” plus Electrum dumps from known BIP39/BIP32 test vectors.

## What the folder contains

| Path | Role |
|------|------|
| `future_predictions/predicted_sequence.txt` | Hex keys labeled Index 0..160 (0-based; Index N = puzzle #N+1) |
| `optimized_prediction/analysis.txt` | Claims ~94% “accuracy” via bit-agreement heuristic |
| `bitcoin_puzzle_analysis/`, `advanced_results/` | Same prediction family + PNG charts / CSV |
| `electrum*`, `wallet_tools/`, `wallet_data/` | Address extractors + ~213k derived addresses |
| `blockchain_scanners/` | Ethereum / IoTeX / token tooling (not BTC puzzle keys) |
| `audit/audit.txt` | Unrelated Arbitrum note |
| `Wallets/` | Empty |

A full recursive download also pulls nested `.git` trees and `node_modules` (Truffle junk). Triage used a selective download under `/tmp/puzz/`.

## Puzzle predictions

`predicted_sequence.txt` reproduces **known solved** puzzle keys through **#66**, then diverges.

| Puzzle | Predicted key matches known? | Derived addr funded? |
|--------|------------------------------|----------------------|
| #1–#66 | Yes (solved keys) | N/A (already claimed) |
| #67 | No | Never funded (`ntx=0`) |
| #71 | No (`1DejD75…` ≠ real `1PWo3Je…`) | Never funded |
| #75–#160 (sampled) | No | Never funded |
| #135 | No (`1C5ZaK8…` ≠ real `16RGFo6…`) | Never funded |

Checked predicted addresses for puzzles #66–#160: **0 with open balance**.

The “94.42% accuracy” in `optimized_prediction/analysis.txt` is **bit-overlap against a short training window**, not ECDSA pubkey verification. The optimized formula already treats a wrong #66→#67 transition as “current,” so later extrapolations cannot hit real puzzle pubkeys.

## Electrum / wallet dumps

- Logs process known seeds including BIP39 **“milk sad wage cup …”** (Milk Sad / Libbitcoin test vector) and standard BIP32 **xprv** test vectors.
- ~212k–215k unique addresses in dumps; dumps also mix in mnemonic text lines.
- Clean base58 sample (300 addrs): **2 ever-used, 0 open balance**.
- Bech32 sample: a few spent dust txs (`ntx>0`, `bal=0`); **no open balance**.
- **0 WIF-like strings** in the selectively downloaded tree.

## Bottom line

This Drive share is a **false lead** for key recovery:

1. Puzzle “solver” output = known keys + failed sequence extrapolation.
2. Wallet dumps = deterministic test-vector derivatives, already empty.
3. No live WIFs, no puzzle #71/#135 (or other unsolved) keys, no funded strays in samples.

Do not spend further cycles on this folder unless new, clearly different material appears (e.g. real `wallet.dat`, non-test seeds, or keys that derive to funded unsolved-puzzle addresses).
