# Local reconstructed working-tree history

These 36 commits live in the local workspace git at `distinguished-kangaroo-main`. They are **not** GitHub `main` commits. Parent order of the Aug 16 snapshot is the Sep 19 tip, so this graph was never force-pushed onto GitHub.

Author on those commits is `Codex Research <codex-research@localhost>`.

| SHA | Date | Subject |
| --- | --- | --- |
| `b63a940` | 2026-09-13 | audit puzzle 140 artifact interpretations |
| `40d7576` | 2026-09-13 | document abandoned session findings |
| `ba23273` | 2026-09-13 | audit adjacent binary windows against puzzle 140 |
| `5812805` | 2026-09-19 | audit private key relationship: fix d2 backtest calibration leak, add blind loo + cpu band d1 hunt |
| `467237e` | 2026-09-19 | correct band hunt P accounting (quadruple-aware) and record audit in playbook |
| `ffcc833` | 2026-09-19 | parameterize band hunt for batch 2 (top-96 R2, ratio d2 candidates) |
| `6ff976e` | 2026-09-19 | shard band hunt across hosts: --start/--count slices + runpod 4x4090 batch-2 deploy |
| `50b2df7` | 2026-09-19 | band140 deploy: jq-1.6 compatible gpu arg, robust create_pod status capture |
| `412bbd7` | 2026-08-16 | Working-tree snapshot import |
| `1d06080` | 2026-08-28 | Working-tree files dated 2026-08-28 |
| `950d83d` | 2026-08-31 | Working-tree files dated 2026-08-31 |
| `b273098` | 2026-09-01 | Working-tree files dated 2026-09-01 |
| `f77bd50` | 2026-09-03 | Working-tree files dated 2026-09-03 |
| `b99fd7e` | 2026-09-04 | Working-tree files dated 2026-09-04 |
| `e384c09` | 2026-09-08 | Working-tree files dated 2026-09-08 |
| `bcd3e7d` | 2026-09-09 | Working-tree files dated 2026-09-09 |
| `ce25405` | 2026-09-10 | Working-tree files dated 2026-09-10 |
| `90aaaf4` | 2026-09-12 | Working-tree files dated 2026-09-12 |
| `9b97c91` | 2026-09-13 | Working-tree files dated 2026-09-13 |
| `bf4bf92` | 2026-09-14 | Working-tree files dated 2026-09-14 |
| `f4b4e3e` | 2026-09-15 | Working-tree files dated 2026-09-15 |
| `3bc241f` | 2026-09-18 | Working-tree files dated 2026-09-18 |
| `d64e0ad` | 2026-09-19 | Working-tree files dated 2026-09-19 |
| `1a5cff5` | 2026-09-20 | Working-tree files dated 2026-09-20 |
| `f3d6514` | 2026-09-25 | Working-tree files dated 2026-09-25 |
| `09859a7` | 2026-10-02 | ChatGPT/Grok conversation catalog |
| `8f2ab93` | 2026-10-04 | Working-tree files dated 2026-10-04 |
| `e0295fe` | 2026-10-08 | Working-tree files dated 2026-10-08 |
| `dc7a5e1` | 2026-10-19 | Working-tree files dated 2026-10-19 |
| `7723bce` | 2026-10-20 | Working-tree files dated 2026-10-20 |
| `8dc6b2a` | 2026-11-08 | Working-tree files dated 2026-11-08 |
| `d19e2a0` | 2026-11-27 | Working-tree files dated 2026-11-27 |
| `55b9df7` | 2026-11-30 | Working-tree files dated 2026-11-30 |
| `4f7bfab` | 2026-12-01 | Working-tree files dated 2026-12-01 |
| `6d3e391` | 2026-12-01 | Index file versions to commits |
| `72f797f` | 2026-12-01 | Research history ledger and conversation overlay notes |

## Tried / happened

### `b63a940` — audit puzzle 140 artifact interpretations

- Date: `2026-09-13T00:09:28-07:00`
- SHA: `b63a94047792af6b8980b84039f09af912d869b2`


**Note**

```
Tried: Audit puzzle 140 artifact interpretations (coordinate, transcription, 32-byte window).

Happened: No private-key relation recovered. Artifacts were interpretations, not a key.

Thought: Early #140 closeout thread: treat published artifacts as claims to test, not as hidden key material.
```

### `40d7576` — document abandoned session findings

- Date: `2026-09-13T00:10:34-07:00`
- SHA: `40d75766896868b903a2b29c34ba9cfb0dd11e76`


**Note**

```
Tried: Document abandoned session findings from OMP/agent reviews.

Happened: Findings recorded; no hunt launched from them.

Thought: Session debris is evidence of what was tried. It is not a remaining search reduction.
```

### `ba23273` — audit adjacent binary windows against puzzle 140

- Date: `2026-09-13T00:12:39-07:00`
- SHA: `ba232737f7241b2fa1f752e5f9651d884cda0689`


**Note**

```
Tried: Audit adjacent binary windows against puzzle 140.

Happened: Windows did not yield a pubkey match.

Thought: Binary-adjacent windows around metadata are a finite check. Negative result stands.
```

### `5812805` — audit private key relationship: fix d2 backtest calibration leak, add blind loo + cpu band d1 hunt

- Date: `2026-09-19T16:24:57-07:00`
- SHA: `58128052e0408f27797319760337a8182d7ade43`


**Note**

```
Tried: Fix Δ2 backtest calibration leak; add blind LOO and CPU banded D1 hunt.

Happened: Self-leaking Δ2 '100% in top-16' dropped to 0/7 once the held-out key's own ratio was excluded.

Thought: A quadruple must be known before a D1 kangaroo is cheaper than one full-interval kangaroo. Band hunts need a held-out Δ2 predictor.
```

### `467237e` — correct band hunt P accounting (quadruple-aware) and record audit in playbook

- Date: `2026-09-19T16:31:41-07:00`
- SHA: `467237e0ca7defc09c7817976c019f205dda0af2`


**Note**

```
Tried: Correct band-hunt success probability to be quadruple-aware; record in playbook.

Happened: P accounting no longer treated an R2 hit as a solve.

Thought: Wrong Δ2 moves R1; D1 windows for adjacent Δ2 are disjoint.
```

### `ffcc833` — parameterize band hunt for batch 2 (top-96 R2, ratio d2 candidates)

- Date: `2026-09-19T16:36:36-07:00`
- SHA: `ffcc83349ff7f8d99a812ce4cc1df7cd2e8baaed`


**Note**

```
Tried: Parameterize batch-2: top-96 R2 and ratio D2 candidates.

Happened: Slot list built; this is ranking, not a discarded remainder.

Thought: FUSED ranking only changes visit order. Exhausting the list still costs Σ√w_i.
```

### `6ff976e` — shard band hunt across hosts: --start/--count slices + runpod 4x4090 batch-2 deploy

- Date: `2026-09-19T17:39:34-07:00`
- SHA: `6ff976e3158ea9333ba6a06a99213c60d1c10cee`


**Note**

```
Tried: Shard band hunt across hosts with --start/--count and RunPod 4×4090 batch-2.

Happened: Deploy path exists. Later batch-2 finished 56 shards / 2688 slots / 0 hits.

Thought: Sharding does not change P_total. Recorded chance stayed ~1e-25.
```

### `50b2df7` — band140 deploy: jq-1.6 compatible gpu arg, robust create_pod status capture

- Date: `2026-09-19T17:43:12-07:00`
- SHA: `50b2df77f813b1a4cbd6dcaa4186ca1fa7451d15`


**Note**

```
Tried: Make band140 deploy jq-1.6 compatible and capture create_pod status.

Happened: Deploy robustness only. No key.

Thought: Last commit on master before the working-tree methods were versioned.
```

### `412bbd7` — Working-tree snapshot import

- Date: `2026-08-16T21:53:35-07:00`
- SHA: `412bbd78da2d9468dec534849fc9efc79daf2427`

Tried: Record the distinguished-kangaroo tree that shares a uniform 2026-08-16 mtime (bulk copy).

Happened: Snapshot only. Per-file authorship inside this blob is not recoverable from git.

Event-Id: mtime-2026-08-16
Sources: filesystem-mtime

**Note**

```
Record the distinguished-kangaroo tree that shares a uniform 2026-08-16 mtime (bulk copy).

Result: Snapshot only. Per-file authorship inside this blob is not recoverable from git.

Sources: filesystem-mtime
```

### `1d06080` — Working-tree files dated 2026-08-28

- Date: `2026-08-28T08:48:57-07:00`
- SHA: `1d060802a362616d2ab17c97623ab869964142c5`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-08-28
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `950d83d` — Working-tree files dated 2026-08-31

- Date: `2026-08-31T02:53:57-07:00`
- SHA: `950d83d7f15f0ebcc7486471cac14d9e35469692`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-08-31
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `b273098` — Working-tree files dated 2026-09-01

- Date: `2026-09-01T00:47:49-07:00`
- SHA: `b273098a1aebd5f5c4e3cb082d7aa8ea8f91438b`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-09-01
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `f77bd50` — Working-tree files dated 2026-09-03

- Date: `2026-09-03T01:31:15-07:00`
- SHA: `f77bd501407a37e78d141d0564eb76c445e46fee`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-09-03
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `b99fd7e` — Working-tree files dated 2026-09-04

- Date: `2026-09-04T00:03:46-07:00`
- SHA: `b99fd7e9b453f15b9c08340f13b36d89f534e5dc`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-09-04
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `e384c09` — Working-tree files dated 2026-09-08

- Date: `2026-09-08T02:14:28-07:00`
- SHA: `e384c096da36db408f3a9c1a37816f80f25e30d0`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-09-08
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `bcd3e7d` — Working-tree files dated 2026-09-09

- Date: `2026-09-09T16:19:59-07:00`
- SHA: `bcd3e7d32c27706664dc4c4ba6fe4379b186c0f3`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-09-09
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `ce25405` — Working-tree files dated 2026-09-10

- Date: `2026-09-10T14:46:33-07:00`
- SHA: `ce25405418cb968b173c5c3542c2e1ab7652784e`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-09-10
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `90aaaf4` — Working-tree files dated 2026-09-12

- Date: `2026-09-12T14:17:24-07:00`
- SHA: `90aaaf4ab85d7d6e5930b0d851d109329477e7b7`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-09-12
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `9b97c91` — Working-tree files dated 2026-09-13

- Date: `2026-09-13T00:06:48-07:00`
- SHA: `9b97c91bada1b7935446b162b972c70e462aa1eb`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-09-13
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `bf4bf92` — Working-tree files dated 2026-09-14

- Date: `2026-09-14T01:24:04-07:00`
- SHA: `bf4bf92fa04054b6e12060b2c804aab029e478b3`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-09-14
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `f4b4e3e` — Working-tree files dated 2026-09-15

- Date: `2026-09-15T18:36:24-07:00`
- SHA: `f4b4e3e18dac2b8737a3771167d701bd4976dd43`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-09-15
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `3bc241f` — Working-tree files dated 2026-09-18

- Date: `2026-09-18T11:25:18-07:00`
- SHA: `3bc241f3450bf7d7f712adf6f335c52b1a79c2a3`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-09-18
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `d64e0ad` — Working-tree files dated 2026-09-19

- Date: `2026-09-19T16:12:48-07:00`
- SHA: `d64e0ad1c6bcf25562fa3ee8e4dfdb917d77d903`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-09-19
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `1a5cff5` — Working-tree files dated 2026-09-20

- Date: `2026-09-20T12:07:37-07:00`
- SHA: `1a5cff58f1141383484930fa08b35d0a19f13661`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-09-20
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `f3d6514` — Working-tree files dated 2026-09-25

- Date: `2026-09-25T13:03:29-07:00`
- SHA: `f3d6514d940d616bdffe659ad2303a4938ea8964`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-09-25
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `09859a7` — ChatGPT/Grok conversation catalog

- Date: `2026-10-02T10:31:43-07:00`
- SHA: `09859a77ac6ec303df35dbbacc23f25a9093dcdf`

Tried: Keep a dated index of 4217 atlas rows so later commits can point at conversation ids.

Happened: Catalog copied into history/. Individual chats are not one commit each.

Event-Id: conversation-atlas-catalog
Sources: conversation-atlas/public/data/conversations.tsv

**Note**

```
Keep a dated index of 4217 atlas rows so later commits can point at conversation ids.

Result: Catalog copied into history/. Individual chats are not one commit each.

Sources: conversation-atlas/public/data/conversations.tsv
```

### `8f2ab93` — Working-tree files dated 2026-10-04

- Date: `2026-10-04T07:50:40-07:00`
- SHA: `8f2ab93378793cb69e53adc0bc6d2fd36a6fa056`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-10-04
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `e0295fe` — Working-tree files dated 2026-10-08

- Date: `2026-10-08T14:51:08-07:00`
- SHA: `e0295fea6697bcfc80500babf7e99908d68555a7`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-10-08
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `dc7a5e1` — Working-tree files dated 2026-10-19

- Date: `2026-10-19T21:00:11-07:00`
- SHA: `dc7a5e12cae1dfb444d4d6893c3adddba7b1191c`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-10-19
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `7723bce` — Working-tree files dated 2026-10-20

- Date: `2026-10-20T01:40:43-07:00`
- SHA: `7723bce541dd449e34ae432ba9f3f08523819254`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-10-20
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `8dc6b2a` — Working-tree files dated 2026-11-08

- Date: `2026-11-08T23:51:54-08:00`
- SHA: `8dc6b2a3df85afc67b4d88f7262c5771aeae0816`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-11-08
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `d19e2a0` — Working-tree files dated 2026-11-27

- Date: `2026-11-27T19:56:13-08:00`
- SHA: `d19e2a05d9bcb196b503f1f96fd710a52056a3f0`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-11-27
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `55b9df7` — Working-tree files dated 2026-11-30

- Date: `2026-11-30T08:09:37-08:00`
- SHA: `55b9df767be5df3a9ce90a30d6459c126b381d86`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-11-30
Sources: filesystem-mtime

**Note**

```
Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Result: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Sources: filesystem-mtime
```

### `4f7bfab` — Working-tree files dated 2026-12-01

- Date: `2026-12-01T02:57:18-08:00`
- SHA: `4f7bfab823c0dd023640ebac16bd35d9cb0114d7`

Tried: Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot.

Happened: Filesystem mtime used as commit date. Conversation notes overlay this when present.

Event-Id: mtime-2026-12-01
Sources: filesystem-mtime

**Note**

```
Tried: Two methods landed in this file version.

1. Cubic remainder digits (Codex 01a230f1, morning): root-domain partition; 6391 forced component transfers; nested residual correction; ±256 repair; Z3 curve/hash/combined 1-bit diagnostics on 83 keys.

2. FUSED R2 probe kangaroo on known pubkeys (Grok 01a23134): one merged FUSED±0.5% interval against puzzle 140's public key, then complements. Holdout on #135.

Happened:

- Partition union is the full 2^70 interval. Forced guesses 0/6391. Correction worse than median baseline. Repair 0/3,159,349. Curve-only SAT 83/83; hash/combined SAT only index 1; decomposition did not change SAT/timeout.
- Probe is 0.391× a full #140 kangaroo (15.3% mass). Exhausting probe+complements is 1.656×. Expected ~0.90× if N>=90 fused ±0.5% coverage 6/10 holds. #135 true R2 sat in the probe. D1 slots were not used.

Thought: C-Theory data reduces kangaroo on a known public key only as a merged-interval visit order. Counting roots, transferring digits, and spawning D1 slots do not shrink the ECDLP.

Sources: codex:01a230f1-64f4-7193-aec3-f1cbaeb3e150; grok:01a23134-1524-7b20-8558-91b737661b67
```

### `6d3e391` — Index file versions to commits

- Date: `2026-12-01T03:05:54-08:00`
- SHA: `6d3e3912e4f1f85754589c71257b6fcc247ee218`

Tried: Attach path/blob/commit notes for reconstructed history.

Happened: history/file-versions.jsonl updated.

Event-Id: file-versions-index

**Note**

```
Tried: Attach path/blob/commit rows so each file version has a note.
Happened: history/file-versions.jsonl records 1555 path+blob+commit rows.
Thought: Per-file notes live here and in git notes --ref=research on the introducing commit.
```

### `72f797f` — Research history ledger and conversation overlay notes

- Date: `2026-12-01T11:20:00-08:00`
- SHA: `72f797f5dd837b4df62197ce5e32d4b373ab84cb`

Tried: Mine Grok/Codex/atlas conversations and filesystem mtimes into dated commits with git notes.

Happened: 26 historically dated commits after the Sep 19 master tip; 8 original commits annotated; 1555 file-version rows. 2026-08-16 is a bulk snapshot (990 uniform mtimes), not per-file authorship. Conversation catalog (4217 atlas rows) is indexed, not one commit per chat.

Event-Id: history-ledger
Sources: grok:01a23134-1524-7b20-8558-91b737661b67, 114 grok summaries, 254 codex rollouts, conversation-atlas

**Note**

```
This is the ledger itself: timeline.jsonl, notes, README. Re-run scripts/research_history.py mine/apply to extend. Do not rewrite the 2026-09-13/19 commits.
```
