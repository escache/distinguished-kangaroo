# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate Compressed Bitcoin Address
# Conversation ID: 6ae94ff4-8249-4d9c-88ed-597a82918d55
# Created: 2023-08-28T00:40:08.325497+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0402--generate-compressed-bitcoin-address--6ae94ff4-8249-4d9c-88ed-597a82918d55/020.py  SHA256: 73a2906abf208e7b464bb118f01a5122dc889df6bf0b605c9814ddab589e10ab
   from web3 import Web3

   # Connect to the Ethereum node
   w3 = Web3(Web3.HTTPProvider('YOUR_ETHEREUM_NODE_URL'))

   # Contract address and ABI
   contract_address = 'YOUR_CONTRACT_ADDRESS'
   contract_abi = [...]
   
   # Current owner's private key
   current_owner_private_key = 'CURRENT_OWNER_PRIVATE_KEY'

   # New owner's address
   new_owner_address = 'NEW_OWNER_ADDRESS'

   # Load contract
   contract = w3.eth.contract(address=contract_address, abi=contract_abi)

   # Prepare the transaction
   nonce = w3.eth.getTransactionCount(w3.eth.account.privateKeyToAccount(current_owner_private_key).address)
   tx = contract.functions.transferOwnership(new_owner_address).buildTransaction({
       'chainId': YOUR_CHAIN_ID,
       'gas': YOUR_GAS_LIMIT,
       'gasPrice': w3.toWei('YOUR_GAS_PRICE_GWEI', 'gwei'),
       'nonce': nonce,
   })

   # Sign and send the transaction
   signed_tx = w3.eth.account.signTransaction(tx, private_key=current_owner_private_key)
   tx_hash = w3.eth.sendRawTransaction(signed_tx.rawTransaction)
   print("Transaction Hash:", tx_hash.hex())
   
