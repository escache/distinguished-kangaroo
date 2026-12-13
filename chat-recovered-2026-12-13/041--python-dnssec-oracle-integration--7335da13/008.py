# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Python DNSSEC Oracle Integration
# Conversation ID: 7335da13-67c5-48ef-b389-f0b20ec464cd
# Created: 2024-05-13T22:55:59.759388+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1283--python-dnssec-oracle-integration--7335da13-67c5-48ef-b389-f0b20ec464cd/018.py  SHA256: 942489caea1b843d28ace786e7ae99ae797bf42c1e28559ac5ef0bec008b71df
     import binascii
     from dataclasses import dataclass
     from typing import List

     @dataclass
     class RRSig:
         name: str
         type: str
         ttl: int
         _class: str
         flush: bool
         data: dict

     @dataclass
     class RRSet:
         name: str
         type: str
         ttl: int
         _class: str
         flush: bool
         data: dict

     @dataclass
     class Proof:
         name: str
         sig: RRSig
         rrs: List[RRSet]

         def to_submit(self):
             name_wire = dns.name.from_text(self.name).to_wire()
             sig_wire = binascii.hexlify(self.sig.data['signature']).decode()
             rrdata_wire = [binascii.hexlify(rr.data['key']).decode() for rr in self.rrs]
             return [name_wire.hex(), sig_wire, rrdata_wire]

     def construct_proof(domain, record_type):
         from .fetch_dns_info import fetch_dns_info

         response = fetch_dns_info(domain, record_type)
         rrsig_record = next((rr for rr in response if rr.rdtype == dns.rdatatype.RRSIG), None)
         rrset_records = [rr for rr in response if rr.rdtype == dns.rdatatype.from_text(record_type)]

         if not rrsig_record or not rrset_records:
             raise ValueError("Missing RRSIG or RRSET in the DNS response")

         rrsig = RRSig(
             name=domain,
             type='RRSIG',
             ttl=0,
             _class='IN',
             flush=False,
             data={
                 'typeCovered': 'DNSKEY',
                 'algorithm': 253,
                 'labels': 0,
                 'originalTTL': 3600,
                 'expiration': 2528174800,
                 'inception': 1526834834,
                 'keyTag': 5647,
                 'signersName': domain,
                 'signature': rrsig_record.to_wire()
             }
         )

         rrsets = [
             RRSet(
                 name=domain,
                 type='DNSKEY',
                 ttl=rr.ttl,
                 _class='IN',
                 flush=False,
                 data={'flags': 257, 'algorithm': 253, 'key': rr.to_wire()}
             ) for rr in rrset_records
         ]

         proof = Proof(
             name=domain,
             sig=rrsig,
             rrs=rrsets
         )

         return proof.to_submit()
     
