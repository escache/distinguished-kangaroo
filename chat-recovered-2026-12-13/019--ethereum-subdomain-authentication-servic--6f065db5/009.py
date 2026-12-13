# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Ethereum Subdomain Authentication Service
# Conversation ID: 6f065db5-425d-4b61-ad9d-35c8a8216c55
# Created: 2023-09-06T06:11:07.270341+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0440--ethereum-subdomain-authentication-servic--6f065db5-425d-4b61-ad9d-35c8a8216c55/035.py  SHA256: 33b6784a4cd88a82d247dfbf0a4e9527ef0a0c8df252a7f6df3e7f65bcb000fe
import json
from web3 import Web3

w3 = Web3(Web3.HTTPProvider('YOUR_ETHEREUM_ENDPOINT'))

def lambda_handler(event, _):
    address = event['address']
    signature = event['signature']

    message = "Authorize for AWS Ethereum Node"
    recovered_address = w3.eth.account.recover_message(Web3.toText(message), signature=signature)
    
    if recovered_address == address:
        # Validate if the address is in your allowlist and has access to AWS Ethereum Node.
        # Provide the encrypted authorization key.
        return {
            "status": "success",
            "authorization_key": "YOUR_ENCRYPTED_KEY"
        }
    else:
        return {
            "status": "failed"
        }
