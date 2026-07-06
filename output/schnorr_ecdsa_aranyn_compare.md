# ECDSA vs Schnorr vs BIP340 — Aranyn analysis

## 1. ECDSA verification (Aranyn)
- Point identity `w·G = s⁻¹(zG + rP)`: **True**
- `r = x(R)` matches Block 1 pubkey: **True**
- Linear form: `w ≡ A + B·d  (A=0x663b49f1febeba3d912a1dd7f9290a8c80e25d21d19e44808d9468f657ff823c, B=0xc93e215eb8b42ba42cb02a49166e0c49c7bd2ac202a30692b47e59fbd76f4a94)`

## 2. Forced Schnorr / BIP340 on published (r,s)
- Vanilla `s·G == R + e·P`: **False** (e=0x442dc7d29a10ee8c87b09c4f146daf6238fbb0ae972bd240a00b9318a0a30170)
- BIP340 `s·G == R + e·P`: **False** (e=0xeaa838cbba26bff2dd9a15b7c306af6b1bff6f240c00031d005297a9dcc99794)
- Published `s` is ECDSA — cannot verify as Schnorr without different s.

## 3. Nonce-reuse & known-w attacks
- ECDSA reuse recovers k,d: **True** / **True**
- Schnorr reuse recovers k,d: **True** / **True**
- Aranyn known-w roundtrip (demo): **True**

## 4. e = H(R || P || m) consistency
- Vanilla e: `0x442dc7d29a10ee8c87b09c4f146daf6238fbb0ae972bd240a00b9318a0a30170`
- BIP340 e: `0xeaa838cbba26bff2dd9a15b7c306af6b1bff6f240c00031d005297a9dcc99794`
- r = 0x96b538… is x(Block1 pubkey), not H(·). Puzzle [X] points at on-chain pubkey x-coordinate.

## 5. Modern BIP340 / MuSig contrast
- Puzzle #110 relay and Aranyn DER are pre-Taproot; ECDSA r=x(R) is the natural 'trace [X]' hook.
- MuSig: Poor fit: Aranyn has one off-chain signer P and one on-chain anchor R. No multi-party nonce ceremony. MuSig would only matter if Block 1 key and signer key were meant to be co-signed — message says manual nonce, not multisig.
