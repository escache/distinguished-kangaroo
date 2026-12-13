# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Shopify API Key Uses
# Conversation ID: 34138cb5-57ee-4d85-b65e-ad564724e4bf
# Created: 2023-12-26T11:10:54.797132+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0861--shopify-api-key-uses--34138cb5-57ee-4d85-b65e-ad564724e4bf/001.py  SHA256: f78e19eaa8c64366a66d96eb6d4c669c70f8b3038f21b5e93b503e8fca07eb2f
import requests

# Replace with your store details and credentials
store_name = "yourstorename"
api_key = "your-api-key"
password = "your-api-password"
api_version = "2023-01"

# The API endpoint for orders
url = f"https://{store_name}.myshopify.com/admin/api/{api_version}/orders.json"

# Basic authentication with API key and password
response = requests.get(url, auth=(api_key, password))

if response.status_code == 200:
    # Parse the JSON response
    orders = response.json()
    print(orders)
else:
    print("Failed to retrieve orders:", response.status_code)
