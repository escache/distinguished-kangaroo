# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Contact Joe Rogan Experience
# Conversation ID: 67629876-16d8-8004-8fcc-a6ca6b595989
# Created: 2024-12-18T09:40:06.285428+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/1771--contact-joe-rogan-experience--67629876-16d8-8004-8fcc-a6ca6b595989/008.py  SHA256: 7125cb4a09e0abff3ca3a594bf520b1e76a2054dcf1f65c7bbe1d4145f96d86a
import requests
from bs4 import BeautifulSoup
import base58

BASE_URL = "https://privatekeyfinder.io/btc-parsers/page/"
OUTPUT_FILE = "decoded_addresses.txt"

def get_addresses(page):
    """Scrape Bitcoin addresses from a specific page."""
    response = requests.get(f"{BASE_URL}{page}")
    soup = BeautifulSoup(response.text, 'html.parser')
    addresses = []
    for tag in soup.find_all('td'):  # Adjust this selector to find addresses
        address = tag.get_text(strip=True)
        if address.startswith("1") or address.startswith("3"):  # Likely BTC addresses
            addresses.append(address)
    return addresses

def decode_address(address):
    """Decode Bitcoin address from base58 to hexadecimal."""
    try:
        hex_data = base58.b58decode(address).hex()
        return hex_data
    except Exception as e:
        return f"Error decoding {address}: {e}"

def main():
    all_addresses = []
    for page in range(1, 50):  # Adjust range based on number of pages
        addresses = get_addresses(page)
        print(f"Page {page}: Found {len(addresses)} addresses")
        all_addresses.extend(addresses)
    
    with open(OUTPUT_FILE, "w") as f:
        for address in all_addresses:
            decoded = decode_address(address)
            f.write(f"{address} -> {decoded}\n")
            print(f"{address} -> {decoded}")

if __name__ == "__main__":
    main()
