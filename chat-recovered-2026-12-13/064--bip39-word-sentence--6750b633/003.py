# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP39 Word Sentence
# Conversation ID: 6750b633-0640-8004-9c10-c5848bfb7751
# Created: 2024-12-04T20:06:11.164663+00:00  Concepts: BIP39/32/44 derivation; Kangaroo/BSGS/Pollard
# Export path: scripts/1745--bip39-word-sentence--6750b633-0640-8004-9c10-c5848bfb7751/005.py  SHA256: 711ae5fcc674ff6a4fabf0f9416ee59ec7912a015e0e74315c9a2328a26cec34
import sys
from mnemonic import Mnemonic
from bip44 import Wallet
import requests

def validate_mnemonic(mnemonic_phrase):
    mnemo = Mnemonic("english")
    return mnemo.check(mnemonic_phrase)

def derive_bitcoin_addresses(mnemonic_phrase):
    wallet = Wallet(mnemonic_phrase)
    
    # Legacy (P2PKH)
    legacy_path = "m/44'/0'/0'/0/0"
    legacy_address = wallet.derive_account_from_path("btc", legacy_path).address()
    
    # SegWit (P2SH)
    segwit_path = "m/49'/0'/0'/0/0"
    segwit_address = wallet.derive_account_from_path("btc", segwit_path).address()
    
    # Native SegWit (Bech32)
    native_segwit_path = "m/84'/0'/0'/0/0"
    native_segwit_address = wallet.derive_account_from_path("btc", native_segwit_path).address()
    
    return {
        "Legacy (P2PKH)": legacy_address,
        "SegWit (P2SH)": segwit_address,
        "Native SegWit (Bech32)": native_segwit_address
    }

def check_bitcoin_balance(address):
    try:
        response = requests.get(f"https://blockchain.info/q/addressbalance/{address}")
        if response.status_code == 200:
            balance_satoshi = int(response.text)
            return balance_satoshi / 1e8  # Convert to BTC
        return None
    except Exception as e:
        print(f"Error fetching Bitcoin balance for {address}: {e}")
        return None

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python derive_bitcoin_addresses.py '<mnemonic_phrase>'")
        sys.exit(1)

    mnemonic_phrase = sys.argv[1]

    if not validate_mnemonic(mnemonic_phrase):
        print("Invalid mnemonic phrase.")
        sys.exit(1)

    print("Valid mnemonic phrase.")

    # Derive addresses for all Bitcoin types
    addresses = derive_bitcoin_addresses(mnemonic_phrase)

    # Display addresses and their balances
    for addr_type, address in addresses.items():
        balance = check_bitcoin_balance(address)
        print(f"{addr_type}: {address}")
        print(f"Balance: {balance} BTC" if balance is not None else "Failed to fetch balance.")
