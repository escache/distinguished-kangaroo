# Hard think (no kangaroo)

## The contradiction

Two rules have been conflated:

| Rule | Formula | Status |
|------|---------|--------|
| **A. Fixed-tail co-shift** | `key(t)=2^(252-t)+0x38·2^(124-t)+0x31` | Exact for ORIG at `t=0`. Peel recovers `#6`. Self-consistent. |
| **B. Nested prev-tail** | `next=frame(t)∘prev` (ADD or XOR) with `prev←last key` | Agrees with A **only** at the single step `frame(0)∘0x31=ORIG`. After that, A and B diverge (`0x48` vs `0xa8` mid, etc.). |

ORIG’s closed form is **A** (tail stuck at `0x31`), not a nested copy of a long previous key.

So every time we “dial in” B against Bitcoin puzzle consecutives, we are fitting a different machine than the one that defines ORIG.

## What is actually verified

```
ORIG = 2^252 + 0x38·2^124 + 0x31
peel(ORIG) = 0x31 = BTC #6
peel again → 0x11 → 0x1 = BTC #1 → 0
```

That is a real link between the sparse hex and **two** known puzzle keys (`#6`, `#1`). It is not a proof that puzzle `#n` is produced by running the same step on puzzle `#n-1`.

## Why BTC consecutive derivation cannot work

Known puzzle privkeys are statistically uniform in `[2^(n-1), 2^n)`:

- mean range position ≈ 0.50
- consecutive ratio ≈ 2.0 (exactly what uniform ranges predict)
- `|key(n) - 2^(n-1) - key(n-1)|` is ~n bits — unstructured residual

A sliding 3-bit mid + MSB + prev is a **sparse** update (O(1) bits of freedom). It cannot track a ~n-bit random residual. Grid search, XOR-delta templates, LSB-anchored mid, hash chains from ORIG, and ~6k generative address checks all fail for the same reason: **wrong complexity class**.

`#70` sharing `low6=0x31` with `#6` is chance (~1.2 expected matches among later keys; 1 observed).

## The structural fork (only coherent options left)

1. **Sparse program as its own object (Rule A)**  
   Generate / reverse the co-shift (and optional XOR-nest) family. Oracle = the program itself, not BTC addresses.  
   Early commit in this branch already said: *use program oracle, not BTC puzzle keys*.

2. **ORIG is a constructed wrapper around `#6`**  
   Someone built `2^252+0x38·2^124+#6`. The “program” explains ORIG ↔ `#6`, nothing else. No further BTC keys exist to dial in.

3. **A different map than consecutive `n-1→n`**  
   Would need an index function `φ` and rule `key(φ(i+1))=F(key(φ(i)))` that backtests on many known keys with one `F`. No such `φ` (doubling, stride-5, ORIG-tape, frame-XOR pairs) survived leave-one-out checks beyond tiny early accidents.

There is no fourth option of the form “keep tuning mid/gap until `#71`’s address falls out” — that would require the sparse step to encode ~70 random bits.

## What “prev as new fixed tail + XOR sliding mid” really defines

That sentence defines **Rule B**, cleanly:

```
frame(t) = 2^(252-t) XOR (0x38 << (124-t))
next(prev,t) = frame(t) XOR prev
```

It is a legitimate generator. Its seed line through `0x31` produces ORIG, then a unique nested chain. Those values have pubkeys/addresses — but they are **not** the Bitcoin puzzle addresses (checked).

Mixing Rule B’s nesting with Rule A’s fixed `0x31` diagram produces the confusion at `k=-1`:

- Rule A: `2000…0700…0031`
- Rule B: `3000…0480…0031`

## Bottom line

Thinking harder does not unlock BTC puzzle keys from this sparse hex. The hex is either (1) a self-contained co-shift program pinned to `#6`, or (2) a wrapper built from `#6`. Consecutive puzzle keys are the wrong target.

Useful next work without kangaroo: treat Rule A/B as **program oracles only** — reverse/forward enumerate, document the state machine, stop scoring on puzzle addresses.
