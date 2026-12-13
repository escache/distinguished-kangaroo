# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Address Analysis
# Conversation ID: 6771f806-d37c-8004-a61f-8c28f1da093b
# Created: 2024-12-30T01:31:50.950212+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1816--bitcoin-address-analysis--6771f806-d37c-8004-a61f-8c28f1da093b/004.py  SHA256: 2b548e5786b9e5e94a4aae35f9b06cd43cb95d0d29e465ab3211ebab337a44ca
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://privatekeyfinder.io/btc-parsers/page/"
OUTPUT_FILE = "datasets/bitcoin_addresses.csv"

def get_addresses(page):
    """Scrapes Bitcoin addresses from a specific page."""
    response = requests.get(f"{BASE_URL}{page}")
    soup = BeautifulSoup(response.text, 'html.parser')
    addresses = []
    for tag in soup.find_all('td'):  # Adjust this selector to find addresses
        address = tag.get_text(strip=True)
        if address.startswith("1") or address.startswith("3"):  # Likely BTC addresses
            addresses.append(address)
    return addresses

def main():
    all_addresses = []
    for page in range(1, 50):  # Adjust the range based on the number of pages
        addresses = get_addresses(page)
        all_addresses.extend(addresses)

    with open(OUTPUT_FILE, "w") as f:
        for address in all_addresses:
            f.write(f"{address}\n")

if __name__ == "__main__":
    main()
