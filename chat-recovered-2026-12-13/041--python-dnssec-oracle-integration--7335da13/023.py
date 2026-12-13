# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Python DNSSEC Oracle Integration
# Conversation ID: 7335da13-67c5-48ef-b389-f0b20ec464cd
# Created: 2024-05-13T22:55:59.759388+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1283--python-dnssec-oracle-integration--7335da13-67c5-48ef-b389-f0b20ec464cd/072.py  SHA256: a9953c396b7b2cf0b28033b08ce125ab538e27f7c0818dfa33941fe8d097debc
from web3 import Web3
from ensdomains.dnsprovejs import DnsProve, DNSRegistrarJs

# Assuming you have a Web3 provider set up
provider = Web3.currentProvider

# Initialize DnsProve
dnsprove = DnsProve(provider)

# Domain name
text_domain = '_ens.matoken.xyz'

# Lookup DNS information
dns_result = dnsprove.lookup('TXT', text_domain)

# Oracle address
oracle_address = '0x123...'

# Get Oracle instance
oracle = dnsprove.getOracle(oracle_address)

# Get proofs
proofs = dns_result['proofs']

if dns_result['found']:
    oracle.submitAll(dns_result, {'from': nonOwner})
elif dns_result['nsec']:
    oracle.deleteProof(
        'TXT', text_domain,
        proofs[-1],
        proofs[-2],
        {'from': nonOwner}
    )
else:
    raise Exception("DNSSEC is not supported")

# If you also want to use DNSRegistrar
dnsregistrar = DNSRegistrarJs(provider, dnsregistraraddress)
claim = dnsregistrar.claim('foo.test')
claim.submit({'from': account})
