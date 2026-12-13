# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Radix Tower Script Development
# Conversation ID: 6a80165a-6a4c-83e8-a416-2e26bd378b41
# Created: 2026-08-15T07:33:51.018387+00:00  Concepts: Bitcoin puzzles; C-Theory decomposition
# Export path: scripts/2116--radix-tower-script-development--6a80165a-6a4c-83e8-a416-2e26bd378b41/028.py  SHA256: c6e6ad4633b128e1aefc281188804a21e854bef0a6a7dbe4941b277d28fece68
import random
from collections import Counter, defaultdict

# Hardcoded solved private keys
SOLVED_KEYS = {
    1: 0x1, 2: 0x3, 3: 0x7, 4: 0x8, 5: 0x15, 6: 0x31,
    7: 0x4c, 8: 0xe0, 9: 0x1d3, 10: 0x202,
    11: 0x483, 12: 0xa7b, 13: 0x1460, 14: 0x2930, 15: 0x68f3,
    16: 0xc936, 17: 0x1764f, 18: 0x3080d, 19: 0x5749f, 20: 0xd2c55,
    21: 0x1ba534, 22: 0x2de40f, 23: 0x556e52, 24: 0xdc2a04, 25: 0x1fa5ee5,
    26: 0x340326e, 27: 0x6ac3875, 28: 0xd916ce8, 29: 0x17e2551e, 30: 0x3d94cd64,
    31: 0x7d4fe747, 32: 0xb862a62e, 33: 0x1a96ca8d8, 34: 0x34a65911d, 35: 0x4aed21170,
    36: 0x9de820a7c, 37: 0x1757756a93, 38: 0x22382facd0, 39: 0x4b5f8303e9, 40: 0xe9ae4933d6,
    41: 0x153869acc5b, 42: 0x2a221c58d8f, 43: 0x6bd3b27c591, 44: 0xe02b35a358f, 45: 0x122fca143c05,
    46: 0x2ec18388d544, 47: 0x6cd610b53cba, 48: 0xade6d7ce3b9b, 49: 0x174176b015f4d, 50: 0x22bd43c2e9354,
    51: 0x75070a1a009d4, 52: 0xefae164cb9e3c, 53: 0x180788e47e326c, 54: 0x236fb6d5ad1f43, 55: 0x6abe1f9b67e114,
    56: 0x9d18b63ac4ffdf, 57: 0x1eb25c90795d61c, 58: 0x2c675b852189a21, 59: 0x7496cbb87cab44f, 60: 0xfc07a1825367bbe,
    61: 0x13c96a3742f64906, 62: 0x363d541eb611abee, 63: 0x7cce5efdaccf6808, 64: 0xf7051f27b09112d4, 65: 0x1a838b13505b26867,
    66: 0x2832ed74f2b5e35ee, 67: 0x730fc235c1942c1ae, 68: 0xbebb3940cd0fc1491, 69: 0x101d83275fb2bc7e0c, 70: 0x349b84b6431a6c4ef1,
    75: 0x4c5ce114686a1336e07,
    80: 0xea1a5c66dcc11b5ad180,
    85: 0x11720c4f018d51b8cebba8,
    90: 0x2ce00bb2136a445c71e85bf,
    95: 0x527a792b183c7f64a0e8b1f4,
    100: 0xaf55fc59c335c8ec67ed24826,
    105: 0x16f14fc2054cd87ee6396b33df3,
    110: 0x35c0d7234df7deb0f20cf7062444,
    115: 0x60f4d11574f5deee49961d9609ac6,
    120: 0xb10f22572c497a836ea187f2e1fc23,
    125: 0x1c533b6bb7f0804e09960225e44877ac,
    130: 0x33e7665705359f04f28b88cf897c603c9,
    135: 0x6d9392a16883f90903d5f78da57af07eb2,
}

puzzle_numbers = sorted(SOLVED_KEYS.keys())
keys = [SOLVED_KEYS[n] for n in puzzle_numbers]
N = len(keys)

# ------------------------------------------------------------
# Mixed radix state
# ------------------------------------------------------------
def mixed_radix_state(k):
    d0 = k % 2
    q1 = k // 2
    d1 = q1 % 3
    q2 = q1 // 3
    d2 = q2 % 5
    q3 = q2 // 5
    d3 = q3 % 7
    q = q3 // 7
    return d0, d1, d2, d3, q

states = [mixed_radix_state(k) for k in keys]

# ------------------------------------------------------------
# Walk-forward frozen rule
# ------------------------------------------------------------
MIN_TRAIN = 30

def frozen_rule(d2):
    return 1 if d2 == 0 else 0

def walk_forward_accuracy(d2_seq, d0_seq):
    correct = 0
    total = 0

    for split in range(MIN_TRAIN, len(d2_seq) - 1):
        # Rule is frozen, so no fitting needed
        pred = frozen_rule(d2_seq[split])
        actual = d0_seq[split + 1]

        if pred == actual:
            correct += 1
        total += 1

    return correct, total

# Observed sequences
d2_seq = [s[2] for s in states]
d0_seq = [s[0] for s in states]

obs_correct, obs_total = walk_forward_accuracy(d2_seq, d0_seq)
obs_acc = obs_correct / obs_total

print("OBSERVED WALK-FORWARD")
print("=" * 78)
print(f"Correct: {obs_correct}/{obs_total}")
print(f"Accuracy: {obs_acc:.6%}")
print()

# ------------------------------------------------------------
# Blocked/rolling null
# ------------------------------------------------------------
NULL_SIMS = 2000

def block_preserving_null(d0_seq):
    """
    Permute d0 values while preserving:
      - order roughly
      - marginal distribution exactly
    by shuffling d0 within rolling blocks of fixed size.
    """
    block_size = 10
    new_seq = d0_seq[:]

    for i in range(0, len(new_seq) - 1, block_size):
        lo = i
        hi = min(i + block_size, len(new_seq))
        block = new_seq[lo:hi]
        random.shuffle(block)
        new_seq[lo:hi] = block

    return new_seq

null_accs = []
null_corrects = []

for sim in range(NULL_SIMS):
    null_d0 = block_preserving_null(d0_seq)
    nc, nt = walk_forward_accuracy(d2_seq, null_d0)
    null_accs.append(nc / nt)
    null_corrects.append(nc)

null_accs_sorted = sorted(null_accs)

p_emp = (sum(1 for a in null_accs_sorted if a >= obs_acc) + 1) / (NULL_SIMS + 1)

print("BLOCKED/ROLLING PERMUTATION NULL")
print("=" * 78)
print(f"Null simulations: {NULL_SIMS}")
print(f"Block size:       10")
print(f"Null mean acc:    {sum(null_accs_sorted)/len(null_accs_sorted):.6%}")
print(f"Null median acc:  {null_accs_sorted[len(null_accs_sorted)//2]:.6%}")
print(f"Null 95th pct:    {null_accs_sorted[int(0.95*len(null_accs_sorted))]:.6%}")
print(f"Null 99th pct:    {null_accs_sorted[int(0.99*len(null_accs_sorted))]:.6%}")
print(f"Observed accuracy: {obs_acc:.6%}")
print(f"Empirical p:       {p_emp:.4f}")

print()
print("DONE.")
