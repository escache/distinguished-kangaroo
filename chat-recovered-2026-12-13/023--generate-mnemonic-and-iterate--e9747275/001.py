# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate Mnemonic and Iterate
# Conversation ID: e9747275-e53f-41a7-896f-1061dcdeed25
# Created: 2023-11-18T06:15:10.038449+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0676--generate-mnemonic-and-iterate--e9747275-e53f-41a7-896f-1061dcdeed25/003.py  SHA256: e6bfcea30d564224ca20d7d729ea794d63448145908157f9078370ba1e5967bc
from bip_utils import Bip39MnemonicGenerator, Bip39SeedGenerator, Bip44, Bip44Coins

def generate_addresses(mnemonic):
    # Generate seed from mnemonic
    seed = Bip39SeedGenerator(mnemonic).Generate()
    
    # Create a Bip44 object for Bitcoin
    bip44_mst_ctx = Bip44.FromSeed(seed, Bip44Coins.BITCOIN)

    # Generate the first 10 addresses
    addresses = []
    for i in range(10):
        bip44_acc_ctx = bip44_mst_ctx.Purpose().Coin().Account(0)
        bip44_chg_ctx = bip44_acc_ctx.Change(False)
        addr = bip44_chg_ctx.AddressIndex(i).PublicAddress()
        addresses.append(addr)

    return addresses

# Read mnemonics from file
with open('mnemonics.txt', 'r') as file:
    mnemonics = file.readlines()

# Open a file to write the output
with open("bitcoin_addresses.txt", "w") as output_file:
    for mnemonic in mnemonics:
        mnemonic = mnemonic.strip()  # Remove newline and whitespaces
        addresses = generate_addresses(mnemonic)
        output_file.write('\n'.join(addresses) + "\n\n")

print("Bitcoin addresses written to bitcoin_addresses.txt")
