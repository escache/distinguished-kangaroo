# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Endian conversion testing
# Conversation ID: 6a7e3722-b7d4-83e8-b798-2ffdb42084fa
# Created: 2026-08-13T21:29:12.754999+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/2114--endian-conversion-testing--6a7e3722-b7d4-83e8-b798-2ffdb42084fa/062.py  SHA256: 08cc53b3f406ac4d5c193e7217b30f74fc6b622b1ac65f03f1b160c12dc383cd
print("\nMOVING-DIAGONAL SWEEP")

for dn in range(1, 21):
    best = None

    for di in range(-2 * dn, 2 * dn + 1):
        flips, total = lag_flips(dn, di)

        if total < 20:
            continue

        rate = flips / total
        z = (flips - total / 2) / math.sqrt(total / 4)

        candidate = (abs(z), z, di, flips, total)

        if best is None or candidate[0] > best[0]:
            best = candidate

    if best:
        _, z, di, flips, total = best
        print(
            f"dn={dn:2d} "
            f"best_di={di:4d} "
            f"z={z:+.3f} "
            f"flips={flips:6d}/{total:6d} "
            f"agreement={1-flips/total:.6f}"
        )
