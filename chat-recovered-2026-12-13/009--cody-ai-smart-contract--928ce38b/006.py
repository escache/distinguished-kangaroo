# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: CODY AI Smart Contract
# Conversation ID: 928ce38b-d506-4393-ae77-405612bc1967
# Created: 2023-05-07T05:26:37.511314+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0131--cody-ai-smart-contract--928ce38b-d506-4393-ae77-405612bc1967/012.py  SHA256: 8ec45eb7dcdc6ee049b079664354fd87b96eda2df30d636f47e230ee09e129ac
from PyQt5.QtWidgets import *
from web3 import Web3, HTTPProvider

# Initialize web3 with an Ethereum node URL
web3 = Web3(HTTPProvider('https://mainnet.infura.io/v3/your-infura-project-id'))

# Get the latest block number
latest_block_number = web3.eth.blockNumber

# Get the balance of an Ethereum address
address = '0x123...'
balance_wei = web3.eth.getBalance(address)
balance_eth = web3.fromWei(balance_wei, 'ether')

# Get the list of transactions for an Ethereum address
tx_list = web3.eth.get_transaction_by_address(address)

# Create and sign a transaction
tx = {'to': '0xabc...', 'value': web3.toWei(1, 'ether')}
signed_tx = web3.eth.account.signTransaction(tx, private_key)

# Send the signed transaction to the Ethereum network
tx_hash = web3.eth.sendRawTransaction(signed_tx.rawTransaction)
