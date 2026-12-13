# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Python Setup Script Guide
# Conversation ID: 9a6bbee2-cf22-46a7-9b9f-2adc8a0727d3
# Created: 2024-05-23T18:18:07.216349+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1321--python-setup-script-guide--9a6bbee2-cf22-46a7-9b9f-2adc8a0727d3/118.py  SHA256: 3a0f69cd484e9f19f029707d51647bdadacee5abcf04ff5c1100998ac5c39946
import dns.resolver
from web3 import Web3
from .initEth import *
from .utils import *

class DnsProver:
    def __init__(self, provider=None):
        self.provider = provider
        self.dnsprove = DnsProve(provider)
        self.web3 = Web3(provider)

    def lookup_and_submit(self, record_type, domain, oracle_address, non_owner, dnsregistrar_address=None, account=None):
        resolver = dns.resolver.Resolver()
        try:
            answers = resolver.resolve(domain, record_type)
        except dns.resolver.NoAnswer:
            raise Exception(f"No DNS records found for {domain}")
        except dns.resolver.NXDOMAIN:
            raise Exception(f"Domain {domain} does not exist")

        records = []
        for rdata in answers:
            record = {
                "name": domain,
                "type": record_type,
                "ttl": rdata.ttl,
                "class": "IN",
                "flush": False,
                "data": {
                    "flags": 257,
                    "algorithm": 253,
                    "key": rdata.to_text()
                }
            }
            records.append(record)

        oracle = self.dnsprove.getOracle(oracle_address)
        proofs = dns_result['proofs']

        if dns_result['found']:
            oracle.submitAll(dns_result, {'from': non_owner})
        elif dns_result['nsec']:
            oracle.deleteProof(
                record_type, domain,
                proofs[-1],
                proofs[-2],
                {'from': non_owner}
            )
        else:
            raise Exception("DNSSEC is not supported")

        if dnsregistrar_address and account:
            dnsregistrar = DNSRegistrarJs(self.provider, dnsregistrar_address)
            claim = dnsregistrar.claim('foo.test')
            claim.submit({'from': account})
