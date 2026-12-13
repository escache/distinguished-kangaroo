# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Ethereum Subdomain Authentication Service
# Conversation ID: 6f065db5-425d-4b61-ad9d-35c8a8216c55
# Created: 2023-09-06T06:11:07.270341+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0440--ethereum-subdomain-authentication-servic--6f065db5-425d-4b61-ad9d-35c8a8216c55/032.py  SHA256: 9c86dd7ae97698562253e578fbc235c4b8d051ec2b4ac5a06e906002b051a2c6
from web3 import Web3
import argparse

w3 = Web3(Web3.HTTPProvider('YOUR_ETHEREUM_PROVIDER'))

def sign_message(private_key):
    message = "Authorize me for accessor.eth"
    signed_message = w3.eth.account.sign_message(Web3.toText(message), private_key)
    return signed_message.signature.hex()

def verify_ownership(address, subdomain):
    contract_address = Web3.toChecksumAddress('YOUR_CONTRACT_ADDRESS')
    contract = w3.eth.contract(address=contract_address, abi=YOUR_CONTRACT_ABI)

    return contract.functions.verifyOwnership(address, subdomain).call()

parser = argparse.ArgumentParser(description="ENS Domain Authenticator")
parser.add_argument('--private_key', type=str, required=True, help='Your private key')
parser.add_argument('--subdomain', type=str, required=True, help='Your subdomain e.g., "username.aws"')
args = parser.parse_args()

signature = sign_message(args.private_key)
is_owner = verify_ownership(w3.eth.account.from_key(args.private_key).address, args.subdomain)

if is_owner:
    print(f"Signature for {args.subdomain}.accessor.eth: {signature}")
else:
    print("You don't own this subdomain.")
