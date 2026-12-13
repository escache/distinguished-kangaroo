# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Mnemonic Checksum Error Explanation
# Conversation ID: 9505ccfd-089e-4ecb-83ae-304717555032
# Created: 2023-11-18T06:36:28.193703+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0677--mnemonic-checksum-error-explanation--9505ccfd-089e-4ecb-83ae-304717555032/004.py  SHA256: 6fec44083aa1e0131dce810cfd20f73f9b3e71739e01b0a9968085de7829e008
from bip_utils import Bip39MnemonicGenerator, Bip39SeedGenerator, Bip44, Bip44Coins, Bip44Changes

def generate_addresses(mnemonic):
    # Generate seed from mnemonic
    seed = Bip39SeedGenerator(mnemonic).Generate()
    
    # Create a Bip44 object for Bitcoin
    bip44_mst_ctx = Bip44.FromSeed(seed, Bip44Coins.BITCOIN)

    # Get account context
    bip44_acc_ctx = bip44_mst_ctx.Purpose().Coin().Account(0)
    # Get change context for external addresses
    bip44_chg_ctx = bip44_acc_ctx.Change(Bip44Changes.CHAIN_EXT)

    # Generate the first 10 addresses
    addresses = [bip44_chg_ctx.AddressIndex(i).PublicAddress() for i in range(10)]

    return addresses

# Rest of your code for file handling remains the same
