# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Analyze Solved Sequence
# Conversation ID: 6a940978-9c74-83e8-9ea9-8cf156af6ce6
# Created: 2026-08-30T10:44:10.443004+00:00  Concepts: Bitcoin puzzles
# Export path: scripts/2131--analyze-solved-sequence--6a940978-9c74-83e8-9ea9-8cf156af6ce6/013.py  SHA256: 96117f5480cab8a717e2cc1bbb212d94d48eed87f6e2fadc5ce435eaa12de080
import pandas as pd
import numpy as np

df = pd.read_csv("/mnt/data/bitcoin-puzzle-all-20260829 (1).csv")

solved = df[df["private_key"].notna()].copy()
solved["k"] = solved["private_key"].map(lambda x: int(str(x), 16))

rows = []

for a, b in zip(solved.iloc[:-1].itertuples(),
                solved.iloc[1:].itertuples()):

    # Only consecutive puzzle numbers
    if b.bits != a.bits + 1:
        continue

    X = a.k ^ b.k

    # v2(X)
    L = (X & -X).bit_length() - 1

    # highest changed bit
    H = X.bit_length() - 1

    # number of changed bits
    W = X.bit_count()

    span = H - L
    density = W / (span + 1)

    rows.append({
        "transition": f"{a.bits}->{b.bits}",
        "X": f"{X:x}",
        "L": L,
        "H": H,
        "W": W,
        "span": span,
        "density": density
    })

r = pd.DataFrame(rows)

print(r.to_string(index=False))

print("\nSUMMARY")
print("transitions:", len(r))
print("L distribution:")
print(r["L"].value_counts().sort_index())

print("\nL lag-1 correlation:",
      r["L"].autocorr(1))

print("\nL -> next-L:")
print(pd.crosstab(
    r["L"].iloc[:-1].to_numpy(),
    r["L"].iloc[1:].to_numpy()
))
