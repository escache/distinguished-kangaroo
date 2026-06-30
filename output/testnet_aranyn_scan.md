# Testnet Aranyn scan

Target r: `0x96b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52`

## Bitcoin testnet / signet

### btc_testnet
- block1_R_compressed `p2pkh` → `n3qTSKbVqQTZUJv2ig9uPyPTDHfWv8nAka`
- block1_R_compressed `p2wpkh` → `tb1q7nfffh4uj7vlrdhq69wdd94jql8xmu8e3fuvpc`
- block1_R_compressed `p2sh-p2wpkh` → `2MwHCYgbWBN8arv9Utw6TpGp2E33CeU8tro`
- block1_R_uncompressed `p2pkh` → `mh83WVoSsTGJAB3aiHJLpmYQCkwtnQ6o76`
- block1_R_uncompressed `p2wpkh` → `tb1qzxdsnr3wnq9z98snn20dqxjxnegcumexywp85x`
- block1_R_uncompressed `p2sh-p2wpkh` → `2N2DSL8GrCRpDq5EqJRVJ5ysS1o7DrUfQH1`
- signer_P `p2pkh` → `mxGU2EX4jRBTEo6ussXgSzBP2XcUUJWUgT`
- signer_P `p2wpkh` → `tb1qk77td3f6rw95rtzf3p9p82c0e92wha72unqmvj`
- signer_P `p2sh-p2wpkh` → `2N4HNUfbUkCoYCduVRAQKduPCF3gL5kivGS`

### btc_signet
- block1_R_compressed `p2pkh` → `n3qTSKbVqQTZUJv2ig9uPyPTDHfWv8nAka`
- block1_R_compressed `p2wpkh` → `tb1q7nfffh4uj7vlrdhq69wdd94jql8xmu8e3fuvpc`
- block1_R_compressed `p2sh-p2wpkh` → `2MwHCYgbWBN8arv9Utw6TpGp2E33CeU8tro`
- block1_R_uncompressed `p2pkh` → `mh83WVoSsTGJAB3aiHJLpmYQCkwtnQ6o76`
- block1_R_uncompressed `p2wpkh` → `tb1qzxdsnr3wnq9z98snn20dqxjxnegcumexywp85x`
- block1_R_uncompressed `p2sh-p2wpkh` → `2N2DSL8GrCRpDq5EqJRVJ5ysS1o7DrUfQH1`
- signer_P `p2pkh` → `mxGU2EX4jRBTEo6ussXgSzBP2XcUUJWUgT`
- signer_P `p2wpkh` → `tb1qk77td3f6rw95rtzf3p9p82c0e92wha72unqmvj`
- signer_P `p2sh-p2wpkh` → `2N4HNUfbUkCoYCduVRAQKduPCF3gL5kivGS`

## Ethereum testnets (Sepolia, Holesky)

- block1_R → `0xd72c34687f9e2decfd7e4ebf18bee39956d20781`
- signer_P → `0x84b17fc7495045d14b99d9c4e8b9eeeb8531b228`

## Results

- BTC variants checked: **18**
- BTC with any tx activity: **2**
- BTC with spends (signatures): **0**
- BTC Aranyn r hits: **0**
- ETH testnet accounts with activity: **0**

### Active BTC testnet/signet addresses
- `mh83WVoSsTGJAB3aiHJLpmYQCkwtnQ6o76` (btc_testnet, block1_R_uncompressed) txs=1 spends=0
- `tb1qzxdsnr3wnq9z98snn20dqxjxnegcumexywp85x` (btc_testnet, block1_R_uncompressed) txs=2 spends=0

No activity on derived Ethereum testnet addresses.

Testnet coins have no mainnet value. Duplicate-r on testnet would still recover the same secp256k1 private key (works on mainnet too).