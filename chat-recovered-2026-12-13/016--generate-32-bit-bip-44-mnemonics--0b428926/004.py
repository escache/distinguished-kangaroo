# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate 32-bit BIP-44 Mnemonics
# Conversation ID: 0b428926-44b2-4d3e-931a-28ecc1e8da78
# Created: 2023-08-27T04:24:39.839498+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0397--generate-32-bit-bip-44-mnemonics--0b428926-44b2-4d3e-931a-28ecc1e8da78/004.py  SHA256: aa578b2f079dd0715e33bf6d39958b3fc78b2e15771c08f722a0c2d3f0e765ba
from bitcoinlib.mnemonic import Mnemonic
from bitcoinlib.wallets import HDWallet

# Mnemonic generated from your previous script
mnemonic = "your mnemonic here"

# Derivation path for BIP-44 (Bitcoin)
derivation_path = "m/44'/0'/0'/0/0"

# Generate a seed from the mnemonic
seed = Mnemonic.to_seed(mnemonic)

# Create an HD wallet
wallet = HDWallet.create_standard(seed)

# Derive the key for the specified path
key = wallet.get_key(path=derivation_path)

# Get the corresponding Bitcoin address
bitcoin_address = key.address()
print("Bitcoin Address:", bitcoin_address)
