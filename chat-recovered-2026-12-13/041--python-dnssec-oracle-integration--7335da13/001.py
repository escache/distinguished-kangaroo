# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Python DNSSEC Oracle Integration
# Conversation ID: 7335da13-67c5-48ef-b389-f0b20ec464cd
# Created: 2024-05-13T22:55:59.759388+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1283--python-dnssec-oracle-integration--7335da13-67c5-48ef-b389-f0b20ec464cd/001.py  SHA256: 5fc2dd0c0d9a171a60e627d6ec61c5cfd60435e2d157c533d60724e9d3d40009
from web3 import Web3
import dns.resolver
import dns.dnssec
import dns.name
import dns.message
import dns.rdatatype

# Connect to Ethereum node
provider_url = 'YOUR_INFURA_OR_ALCHEMY_URL'
web3 = Web3(Web3.HTTPProvider(provider_url))

# DNSSEC Oracle contract ABI and address
oracle_abi = 'YOUR_ORACLE_CONTRACT_ABI'
oracle_address = '0x123...'

# Initialize contract
oracle_contract = web3.eth.contract(address=oracle_address, abi=oracle_abi)

# Fetch DNS information and construct proofs
def fetch_dns_info(domain, record_type):
    resolver = dns.resolver.Resolver()
    query = dns.message.make_query(domain, record_type, want_dnssec=True)
    response = resolver.resolve(query)
    answer = response.answer

    if not answer:
        raise ValueError(f"No DNS record found for {domain} with type {record_type}")

    return answer

# Construct proof
def construct_proof(domain, record_type):
    response = fetch_dns_info(domain, record_type)
    rrsig = next((rr for rr in response if rr.rdtype == dns.rdatatype.RRSIG), None)
    rrset = next((rr for rr in response if rr.rdtype == dns.rdatatype.from_text(record_type)), None)

    if not rrsig or not rrset:
        raise ValueError("Missing RRSIG or RRSET in the DNS response")

    name = dns.name.from_text(domain).to_wire()
    sigwire = rrsig.to_wire()
    rrdata = rrset.to_wire()

    return {
        "name": name.hex(),
        "sig": sigwire.hex(),
        "rrdata": rrdata.hex()
    }

# Submit proof to Oracle contract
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

# Example usage
domain = '_ens.matoken.xyz'
record_type = 'TXT'
from_address = 'YOUR_ETH_ADDRESS'
private_key = 'YOUR_PRIVATE_KEY'

try:
    receipt = submit_proof(domain, record_type, from_address, private_key)
    print(f"Transaction successful with hash: {receipt.transactionHash.hex()}")
except ValueError as e:
    print(f"Error: {e}")
