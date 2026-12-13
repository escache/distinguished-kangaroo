# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP39 Word Sentence
# Conversation ID: 6750b633-0640-8004-9c10-c5848bfb7751
# Created: 2024-12-04T20:06:11.164663+00:00  Concepts: BIP39/32/44 derivation; Kangaroo/BSGS/Pollard
# Export path: scripts/1745--bip39-word-sentence--6750b633-0640-8004-9c10-c5848bfb7751/004.py  SHA256: a08c74bd5fd619f3ba5a290e334a60d1cb0777cbaac7fe0a406ba1dd368b5cf7
import sys
from mnemonic import Mnemonic
from bip44 import Wallet
import requests

def validate_mnemonic(mnemonic_phrase):
    mnemo = Mnemonic("english")
    return mnemo.check(mnemonic_phrase)

def derive_bitcoin_address(mnemonic_phrase):
    wallet = Wallet(mnemonic_phrase)
    # Derive the first Bitcoin address (mainnet)
    btc_address = wallet.derive_account("btc", account=0).address()
    return btc_address

def derive_ethereum_address(mnemonic_phrase):
    wallet = Wallet(mnemonic_phrase)
    # Derive the first Ethereum address
    eth_address = wallet.derive_account("eth", account=0).address()
    return eth_address

def check_bitcoin_balance(address):
    try:
        response = requests.get(f"https://blockchain.info/q/addressbalance/{address}")
        if response.status_code == 200:
            balance_satoshi = int(response.text)
            return balance_satoshi / 1e8  # Convert to BTC
        return None
    except Exception as e:
        print(f"Error fetching Bitcoin balance: {e}")
        return None

def check_ethereum_balance(address):
    try:
        response = requests.get(f"https://api.etherscan.io/api?module=account&action=balance&address={address}&tag=latest&apikey=YourApiKeyToken")
        if response.status_code == 200:
            data = response.json()
            if data["status"] == "1":
                balance_wei = int(data["result"])
                return balance_wei / 1e18  # Convert to ETH
        return None
    except Exception as e:
        print(f"Error fetching Ethereum balance: {e}")
        return None

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python validate_and_check.py '<mnemonic_phrase>'")
        sys.exit(1)

    mnemonic_phrase = sys.argv[1]

    if not validate_mnemonic(mnemonic_phrase):
        print("Invalid mnemonic phrase.")
        sys.exit(1)

    print("Valid mnemonic phrase.")

    # Derive addresses
    btc_address = derive_bitcoin_address(mnemonic_phrase)
    eth_address = derive_ethereum_address(mnemonic_phrase)

    print(f"Bitcoin Address: {btc_address}")
    print(f"Ethereum Address: {eth_address}")

    # Check balances
    btc_balance = check_bitcoin_balance(btc_address)
    eth_balance = check_ethereum_balance(eth_address)

    print(f"Bitcoin Balance: {btc_balance} BTC" if btc_balance is not None else "Failed to fetch Bitcoin balance.")
    print(f"Ethereum Balance: {eth_balance} ETH" if eth_balance is not None else "Failed to fetch Ethereum balance.")
