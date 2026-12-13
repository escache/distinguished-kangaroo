# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Python DNSSEC Oracle Integration
# Conversation ID: 7335da13-67c5-48ef-b389-f0b20ec464cd
# Created: 2024-05-13T22:55:59.759388+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1283--python-dnssec-oracle-integration--7335da13-67c5-48ef-b389-f0b20ec464cd/005.py  SHA256: df7d32699b530ff7b76cb212be8a2bb2b8a1ff406eb124958203bd2172b9cb6c
   def submit_proof(domain, record_type, from_address, private_key):
       proof = construct_proof(domain, record_type)

       # Prepare the transaction
       txn = oracle_contract.functions.submitProof(
           proof['name'], proof['sig'], proof['rrdata']
       ).build_transaction({
           'from': from_address,
           'nonce': web3.eth.get_transaction_count(from_address),
           'gas': 3000000,
           'gasPrice': web3.toWei('20', 'gwei')
       })

       # Sign and send the transaction
       signed_txn = web3.eth.account.sign_transaction(txn, private_key=private_key)
       tx_hash = web3.eth.send_raw_transaction(signed_txn.rawTransaction)
       receipt = web3.eth.wait_for_transaction_receipt(tx_hash)

       return receipt
   
