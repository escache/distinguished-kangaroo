# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: GPU-based Ethereum Address Generation
# Conversation ID: e23589c6-9730-4e30-bfc3-469359aae851
# Created: 2023-03-26T04:29:52.691043+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0034--gpu-based-ethereum-address-generation--e23589c6-9730-4e30-bfc3-469359aae851/010.py  SHA256: 71e23157c0ff741cfe09b05462f00b35fc60ee10890219697ae6844a18141c85
import ecdsa
import os
import pyopencl as cl
import struct
from binascii import hexlify, unhexlify


def search(byte_str, byte_list):
    for i, item in enumerate(byte_list):
        if item == byte_str:
            return i
    return -1


# Set the environment variable PYOPENCL_CTX='0' to avoid being asked again.
os.environ["PYOPENCL_CTX"] = '0'

# Step 1: Generate a random private key
private_key = os.urandom(32)

# Step 2: Derive the public key
curve = ecdsa.curves.SECP256k1
G = curve.generator
p192 = 1 << 192
p192_G = ecdsa.ellipticcurve.Point(curve.curve, curve.curve._mul(G, p192))
public_key = ecdsa.VerifyingKey.from_public_point(p192_G, curve)

# Step 3: Generate public keys using previous round's public keys
precomputed_public_keys = []
for i in range(2**32):
    private_key_bytes = struct.pack('>Q', i) + b'\x00' * 24
    point = ecdsa.SigningKey.from_string(private_key_bytes, curve=curve).get_verifying_key().pubkey.point
    precomputed_public_keys.append(point.x().to_bytes(32, 'big')[24:])

j = 0
current_round_public_keys = [public_key.to_string()]
while True:
    # Step 4: Subtract all the public keys from G to get the public keys in the previous round
    j -= 1
    previous_round_public_keys = []
    for public_key in current_round_public_keys:
        point = ecdsa.ellipticcurve.Point(curve.curve, int.from_bytes(public_key, 'big'))
        previous_round_public_keys.append((point - G).x().to_bytes(32, 'big'))

    # Step 5: Check if any of the public keys generated in step 4 are in the precomputed data set
    for public_key in previous_round_public_keys:
        index = search(public_key[24:], precomputed_public_keys)
        if index != -1:
            print("Collision found!")
            print("Private key is: %064x" % ((index << 32) + int.from_bytes(public_key[:24], 'big')))
            exit(0)

    # Step 6: If no collision found, repeat from Step 3
    print("No collision found in round %d" % j)
    current_round_public_keys = previous_round_public_keys
