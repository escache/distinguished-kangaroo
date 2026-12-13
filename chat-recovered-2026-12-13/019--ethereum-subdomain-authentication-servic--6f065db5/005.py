# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Ethereum Subdomain Authentication Service
# Conversation ID: 6f065db5-425d-4b61-ad9d-35c8a8216c55
# Created: 2023-09-06T06:11:07.270341+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0440--ethereum-subdomain-authentication-servic--6f065db5-425d-4b61-ad9d-35c8a8216c55/027.py  SHA256: 8b627b3de29bde6dcbbaee408b59f0d1285d180bc2b183cf44813d629cf9f6b2
import json
from web3 import Web3

w3 = Web3(Web3.HTTPProvider('<Your_Ethereum_RPC_URL>'))

def verify_signature(wallet_address, signature):
    nonce = "Authenticate for AWS Ethereum Node"
    rec_address = w3.eth.account.recover_message(Web3.toText(nonce), signature=signature)
    return rec_address.lower() == wallet_address.lower()

def lambda_handler(event, context):
    wallet_address = event["wallet"]
    signature = event["signature"]

    if verify_signature(wallet_address, signature):
        # Assuming we forward the request to Ethereum node here (Can use boto3)
        return {
            "statusCode": 200,
            "body": json.dumps({"message": "Authentication Successful!"})
        }
    else:
        return {
            "statusCode": 403,
            "body": json.dumps({"message": "Authentication Failed!"})
        }
}
