# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Python DNSSEC Oracle Integration
# Conversation ID: 7335da13-67c5-48ef-b389-f0b20ec464cd
# Created: 2024-05-13T22:55:59.759388+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1283--python-dnssec-oracle-integration--7335da13-67c5-48ef-b389-f0b20ec464cd/066.py  SHA256: b6303256192b39bb1407e3170367221f7d1ebe7b199f6f234e94e19b44fdd6a4
import hashlib

def build_proof(name, rrsig, rrset):
    proof = {
        "name": name,
        "rrsig": rrsig,
        "rrset": rrset
    }
    return proof

def construct_rrsig(name, type, ttl, algorithm, key, signature):
    return {
        "name": name,
        "type": type,
        "ttl": ttl,
        "class": "IN",
        "flush": False,
        "data": {
            "typeCovered": type,
            "algorithm": algorithm,
            "labels": 0,
            "originalTTL": ttl,
            "expiration": 2528174800,
            "inception": 1526834834,
            "keyTag": 5647,
            "signersName": name,
            "signature": signature
        }
    }

def construct_rrset(name, type, ttl, flags, algorithm, key):
    return {
        "name": name,
        "type": type,
        "ttl": ttl,
        "class": "IN",
        "flush": False,
        "data": {
            "flags": flags,
            "algorithm": algorithm,
            "key": key
        }
    }

def hash_data(data):
    return hashlib.sha256(data.encode()).hexdigest()
