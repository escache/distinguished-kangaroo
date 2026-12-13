# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Mnemonic Checksum Error Explanation
# Conversation ID: 9505ccfd-089e-4ecb-83ae-304717555032
# Created: 2023-11-18T06:36:28.193703+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0677--mnemonic-checksum-error-explanation--9505ccfd-089e-4ecb-83ae-304717555032/013.py  SHA256: 54ef2e8e44b360da5eae0d5e17273cdf7af54161ee72ace67010f670b5672d38
from bip_utils import Bip39SeedGenerator, Bip44, Bip44Coins, Bip44Changes

def generate_addresses(mnemonic):
    # Generate seed from mnemonic
    seed = Bip39SeedGenerator(mnemonic).Generate()
    
    # Create a Bip44 master context for Bitcoin
    bip44_mst_ctx = Bip44.FromSeed(seed, Bip44Coins.BITCOIN)

    # Generate the first 10 addresses
    addresses = []
    for i in range(10):
        # Derive the address
        bip44_addr_obj = bip44_mst_ctx.Purpose().Coin().Account(0).Change(Bip44Changes.CHAIN_EXT).AddressIndex(i)
        addr = bip44_addr_obj.PublicKey().ToAddress()
        addresses.append(addr)

    return addresses

# Read mnemonics from the file and generate addresses
with open('mnemonics.txt', 'r') as file:
    mnemonics = file.readlines()

# Open a file to write the generated Bitcoin addresses
with open("bitcoin_addresses.txt", "w") as output_file:
    for mnemonic in mnemonics:
        mnemonic = mnemonic.strip()  # Remove newline and whitespaces
        if mnemonic:  # Check if the mnemonic is not empty
            addresses = generate_addresses(mnemonic)
            output_file.write('\n'.join(addresses) + "\n\n")

print("Bitcoin addresses written to bitcoin_addresses.txt")
