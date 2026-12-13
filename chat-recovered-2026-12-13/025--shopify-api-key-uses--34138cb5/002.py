# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Shopify API Key Uses
# Conversation ID: 34138cb5-57ee-4d85-b65e-ad564724e4bf
# Created: 2023-12-26T11:10:54.797132+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0861--shopify-api-key-uses--34138cb5-57ee-4d85-b65e-ad564724e4bf/003.py  SHA256: c25326717a94a5debc74338885f90c4b59e016e9a4f9efe3ff16b7e6d5631a74
import os
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Retrieve credentials from environment variables
store_name = os.getenv("SHOPIFY_STORE_NAME")
api_key = os.getenv("SHOPIFY_API_KEY")
password = os.getenv("SHOPIFY_API_PASSWORD")

def get_shopify_orders():
    # Endpoint for orders
    url = f"https://{store_name}.myshopify.com/admin/api/2023-01/orders.json"

    try:
        # Make the API request
        response = requests.get(url, auth=(api_key, password))

        # Check if the request was successful
        if response.status_code == 200:
            # Parse and return the JSON response
            return response.json()
        else:
            print("Failed to retrieve orders. Status code:", response.status_code)
            return None
    except Exception as e:
        print("An error occurred:", e)
        return None

# Fetch and print order data
orders = get_shopify_orders()
if orders:
    print(orders)
