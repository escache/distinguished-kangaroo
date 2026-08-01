# Puzzle pubkey reflection scan

- Puzzles with pubkey: **88**
- Solved: private key matches published branch: **82**
- Solved: CSV private/pub mismatch: **0**
- Hits vs user signature / Block1 / Aranyn: **2** / **0**

## User signature
- R from verify: `02e0a8b039282faf6fe0fd769cfbc4b6b4cf8758ba68220eac420e32b91ddfa673`
- Signer P: `035bc34b30e08926f04d1c766401a5b6842574e306c7b7224ff0ac6f82e550f493`

## Signature / signer hits

- Puzzle **#160** `published` → user_r_equals_x (`02e0a8b039282faf6fe0fd769cfbc4b6b4cf8758ba68220eac420e32b91ddfa673`)
- Puzzle **#160** `reflected` → user_r_equals_x (`03e0a8b039282faf6fe0fd769cfbc4b6b4cf8758ba68220eac420e32b91ddfa673`)

## Reflection rule (verified on solved puzzles)
d*G = published; (-d)*G = reflected (y -> -y mod p)

For each puzzle: `published` = CSV pubkey; `reflected` = flip 02↔03 (same x, y' = -y mod p).