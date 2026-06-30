# SegWit Aranyn r-scan

Target r (Block 1 x-coord): `0x96b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52`

## Derived addresses

- **block1_R_compressed** `p2pkh` → `1PKW9GWX2P2JhCSR17BXa4B8MJ4ozUjW9Y`
- **block1_R_compressed** `p2wpkh` → `bc1q7nfffh4uj7vlrdhq69wdd94jql8xmu8em08l6t`
- **block1_R_compressed** `p2sh-p2wpkh` → `35izUwfUZudEf8WwDoUbCKpm1gq2vd9Nmv`
- **block1_R_uncompressed** `p2pkh` → `12c6DSiU4Rq3P4ZxziKxzrL5LmMBrzjrJX`
- **block1_R_uncompressed** `p2wpkh` → `bc1qzxdsnr3wnq9z98snn20dqxjxnegcumexwg6504`
- **block1_R_uncompressed** `p2sh-p2wpkh` → `3AfEGPLpayJsdHcHdHsRU2tAoSu46ZFqrm`
- **signer_P** `p2pkh` → `1HkWjBS5vPkCTgdJAJZJd4y4AY1mY6oE2E`
- **signer_P** `p2wpkh` → `bc1qk77td3f6rw95rtzf3p9p82c0e92wha72k4mghp`
- **signer_P** `p2sh-p2wpkh` → `3CjAQvfT8kJBzrGwk2nT1xPw2hUALwkCeR`

## Results

- Variants checked: **9**
- Any tx activity: **1**
- Spend activity: **0**
- r hits on derived addresses: **0**
- Relay cluster bc1 checked: **0**
- r hits in relay cluster: **0**

No on-chain ECDSA signature with Aranyn r on derived SegWit/legacy addresses.

P2WPKH and P2SH-P2WPKH spends put ECDSA (r,s) in witness[0]; Taproot (bc1p) uses Schnorr and cannot match ECDSA r. Nonce reuse needs a second signature with same r from signer P.