# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Python DNSSEC Oracle Integration
# Conversation ID: 7335da13-67c5-48ef-b389-f0b20ec464cd
# Created: 2024-05-13T22:55:59.759388+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1283--python-dnssec-oracle-integration--7335da13-67c5-48ef-b389-f0b20ec464cd/004.py  SHA256: 13c99388b72d50e3698ae8e47de34849c45fbb30ed92c99291af7cb30df30848
   import dns.resolver
   import dns.dnssec
   import dns.name
   import dns.message
   import dns.rdatatype

   def fetch_dns_info(domain, record_type):
       resolver = dns.resolver.Resolver()
       query = dns.message.make_query(domain, record_type, want_dnssec=True)
       response = resolver.resolve(query)
       answer = response.answer

       if not answer:
           raise ValueError(f"No DNS record found for {domain} with type {record_type}")

       return answer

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
   
