# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Radix Tower Script Development
# Conversation ID: 6a80165a-6a4c-83e8-a416-2e26bd378b41
# Created: 2026-08-15T07:33:51.018387+00:00  Concepts: Bitcoin puzzles; C-Theory decomposition
# Export path: scripts/2116--radix-tower-script-development--6a80165a-6a4c-83e8-a416-2e26bd378b41/024.py  SHA256: 95196b16c14ad0fd1027e0c47465f30dc97c57e81aec589b2c455ba22e1d8038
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
# Walk-forward validation
# ------------------------------------------------------------
def majority_rule(pairs):
    """
    Given (d2, d0_next) training pairs, return majority class for each d2.
    If tie, default to 0.
    """
    cond = defaultdict(Counter)
    for a, b in pairs:
        cond[a][b] += 1

    rule = {}
    for a, dest_counter in cond.items():
        top_b, top_count = dest_counter.most_common(1)[0]
        total = sum(dest_counter.values())
        rule[a] = top_b
    return rule

# Minimum training size
MIN_TRAIN = 30

correct = 0
total = 0

for split in range(MIN_TRAIN, N - 1):
    train_pairs = []
    for i in range(split):
        d2 = states[i][2]
        d0_next = states[i + 1][0]
        train_pairs.append((d2, d0_next))

    rule = majority_rule(train_pairs)

    # Predict next parity
    d2_now = states[split][2]
    if d2_now in rule:
        pred = rule[d2_now]
    else:
        pred = 0  # default if unseen

    actual = states[split + 1][0]

    correct += (pred == actual)
    total += 1

accuracy = correct / total

print("WALK-FORWARD VALIDATION: d2(t) -> d0(t+1)")
print("=" * 78)
print(f"Training start:      first {MIN_TRAIN} transitions")
print(f"Predictions made:    {total}")
print(f"Correct:             {correct}")
print(f"Accuracy:            {accuracy:.6%}")
print(f"Chance baseline:     ~50%")
print()

# Exact binomial test vs 0.5
import math

def exact_binomial_two_sided(correct, total):
    p0 = 0.5
    if correct >= total * p0:
        p = 0.0
        for k in range(correct, total + 1):
            p += math.comb(total, k) * (p0 ** k) * ((1 - p0) ** (total - k))
        return min(2 * p, 1.0)
    else:
        p = 0.0
        for k in range(0, correct + 1):
            p += math.comb(total, k) * (p0 ** k) * ((1 - p0) ** (total - k))
        return min(2 * p, 1.0)

p_binom = exact_binomial_two_sided(correct, total)

print(f"Exact two-sided binomial p: {p_binom:.4f}")
print()

# Show the learned rule at the final split
final_train_pairs = []
for i in range(N - 2):
    final_train_pairs.append((states[i][2], states[i + 1][0]))

final_rule = majority_rule(final_train_pairs)

print("FINAL RULE FROM ALL BUT LAST TRANSITION")
for d2 in sorted(final_rule):
    print(f"  d2={d2} -> predict d0_next={final_rule[d2]}")

last_d2 = states[N - 2][2]
actual_last_d0 = states[N - 1][0]
print(f"\nLast prediction: d2={last_d2} -> predicted d0_next={final_rule.get(last_d2, 0)}, actual={actual_last_d0}")

print("\nDONE.")
