# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Get xpubs from Electrum.
# Conversation ID: d9237a3e-6afc-4896-8a3e-b4ce3fadf06e
# Created: 2024-05-17T12:29:00.034579+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1303--get-xpubs-from-electrum--d9237a3e-6afc-4896-8a3e-b4ce3fadf06e/003.py  SHA256: 40f34765fec53ec30b9b73f9117ae5ac29992f783209075ffdcb25a91ad8f8ab
import subprocess
import json

ELECTRUM_PATH = '/path/to/electrum'  # Replace this with the actual path to the Electrum executable

def run_electrum_command(command):
    """Run an Electrum command and return the output as a JSON object."""
    result = subprocess.run([ELECTRUM_PATH] + command, capture_output=True, text=True)
    if result.returncode != 0:
        raise Exception(f"Command failed: {' '.join(command)}\n{result.stderr}")
    return json.loads(result.stdout)

def get_wallet_xpubs():
    """Get the xpubs for all derivation paths in the wallet."""
    # Get the list of all addresses in the wallet
    addresses = run_electrum_command(['listaddresses'])

    # Extract xpubs from all derivation paths
    xpubs = {}
    for address in addresses:
        # Get the derivation path for the address
        derivation_path = run_electrum_command(['getaddresspath', address])
        # Get the xpub for the derivation path
        xpub = run_electrum_command(['getmasterpubkey', derivation_path])
        xpubs[address] = xpub

    return xpubs

if __name__ == "__main__":
    try:
        xpubs = get_wallet_xpubs()
        for address, xpub in xpubs.items():
            print(f"Address: {address}\nxpub: {xpub}\n")
    except Exception as e:
        print(f"An error occurred: {e}")
