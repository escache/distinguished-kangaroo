# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Python DNSSEC Oracle Integration
# Conversation ID: 7335da13-67c5-48ef-b389-f0b20ec464cd
# Created: 2024-05-13T22:55:59.759388+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1283--python-dnssec-oracle-integration--7335da13-67c5-48ef-b389-f0b20ec464cd/057.py  SHA256: 3d7f421f98859d5d66904eb8c20950d5133a079035dac8ac9640043ae0f30dd9
import unittest
from dnssec_proof.utils import build_proof, construct_rrsig, construct_rrset

class TestUtils(unittest.TestCase):
    def test_build_proof(self):
        name = "."
        rrsig = {}
        rrset = []
        proof = build_proof(name, rrsig, rrset)
        self.assertEqual(proof["name"], name)
        self.assertEqual(proof["rrsig"], rrsig)
        self.assertEqual(proof["rrset"], rrset)

    def test_construct_rrsig(self):
        rrsig = construct_rrsig('.', 'RRSIG', 3600, 253, 'key', 'signature')
        self.assertEqual(rrsig['name'], '.')
        self.assertEqual(rrsig['type'], 'RRSIG')
        self.assertEqual(rrsig['data']['algorithm'], 253)

    def test_construct_rrset(self):
        rrset = construct_rrset('.', 'DNSKEY', 3600, 257, 253, 'key')
        self.assertEqual(rrset['name'], '.')
        self.assertEqual(rrset['type'], 'DNSKEY')
        self.assertEqual(rrset['data']['algorithm'], 253)

if __name__ == '__main__':
    unittest.main()
