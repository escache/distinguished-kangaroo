# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Private key address generation
# Conversation ID: 67ae43ed-16d8-8004-a0f9-2d5fc34530f5
# Created: 2025-02-13T19:11:41.291490+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1923--private-key-address-generation--67ae43ed-16d8-8004-a0f9-2d5fc34530f5/007.py  SHA256: 77090041752d99f09592acb02bdd4c54f2425d5920d62ccdf558b8ff8d570223
import struct

def ripemd160(message: bytes) -> bytes:
    """
    Pure-Python RIPEMD-160 implementation.
    Returns the 20-byte hash for the given input message.
    """
    def ROL(x, n):
        return ((x << n) | (x >> (32 - n))) & 0xffffffff

    # Initial hash values (little-endian)
    h0 = 0x67452301
    h1 = 0xefcdab89
    h2 = 0x98badcfe
    h3 = 0x10325476
    h4 = 0xc3d2e1f0

    # Pre-processing: padding the message
    ml = len(message) * 8  # message length in bits
    message += b'\x80'
    while (len(message) % 64) != 56:
        message += b'\x00'
    message += struct.pack('<Q', ml)

    # Define per-round rotation amounts for left and right lines (80 steps each)
    r1 = [
         11, 14, 15, 12,  5,  8,  7,  9, 11, 13, 14, 15,  6,  7,  9,  8,
          7,  6,  8, 13, 11,  9,  7, 15,  7, 12, 15,  9, 11,  7, 13, 12,
         11, 13,  6,  7, 14,  9, 13, 15, 14,  8, 13,  6,  5, 12,  7,  5,
         11, 12, 14, 15, 14, 15,  9,  8,  9, 14,  5,  6,  8,  6,  5, 12,
          9, 15,  5, 11,  6,  8, 13, 12,  5, 12, 13, 14, 11,  8,  5,  6
    ]
    r2 = [
          8,  9,  9, 11, 13, 15, 15,  5,  7,  7,  8, 11, 14, 14, 12,  6,
          9, 13, 15,  7, 12,  8,  9, 11,  7,  7, 12,  7,  6, 15, 13, 11,
          9,  7, 15, 11,  8,  6,  6, 14, 12, 13,  5, 14, 13, 13,  7,  5,
         15,  5,  8, 11, 14, 14,  6, 14,  6,  9, 12,  9, 12,  5, 15,  8,
          8,  9,  9, 11, 13, 15, 15,  5,  7,  7,  8, 11, 14, 14, 12,  6
    ]
    # Message word order for left and right lines:
    r_left = [
         0,  1,  2,  3,  4,  5,  6,  7,  8,  9, 10, 11, 12, 13, 14, 15,
         7,  4, 13,  1, 10,  6, 15,  3, 12,  0,  9,  5,  2, 14, 11,  8,
         3, 10, 14,  4,  9, 15,  8,  1,  2,  7,  0,  6, 13, 11,  5, 12,
         1,  9, 11, 10,  0,  8, 12,  4, 13,  3,  7, 15, 14,  5,  6,  2,
         4,  0,  5,  9,  7, 12,  2, 10, 14,  1,  3,  8, 11,  6, 13, 15
    ]
    r_right = [
         5, 14,  7,  0,  9,  2, 11,  4, 13,  6, 15,  8,  1, 10,  3, 12,
         6, 11,  3,  7,  0, 13,  5, 10, 14, 15,  8, 12,  4,  9,  1,  2,
        15,  5,  1,  3,  7, 14,  6,  9, 11,  8, 12,  2, 10,  0,  4, 13,
         8,  6,  4,  1,  3, 11, 15,  0,  5, 12,  2, 13,  9,  7, 10, 14,
        12, 15, 10,  4,  1,  5,  8,  7,  6,  2, 13, 14,  0,  3,  9, 11
    ]
    # Constants for left and right rounds
    K_left = [0x00000000, 0x5a827999, 0x6ed9eba1, 0x8f1bbcdc, 0xa953fd4e]
    K_right = [0x50a28be6, 0x5c4dd124, 0x6d703ef3, 0x7a6d76e9, 0x00000000]

    # Process the message in successive 512-bit (64-byte) chunks
    for i in range(0, len(message), 64):
        block = message[i:i+64]
        # Break chunk into sixteen 32-bit little-endian words:
        X = list(struct.unpack('<16I', block))

        # Initialize working variables for left and right lines:
        A1, B1, C1, D1, E1 = h0, h1, h2, h3, h4
        A2, B2, C2, D2, E2 = h0, h1, h2, h3, h4

        for j in range(80):
            # Left line
            if j < 16:
                f = A1 ^ B1 ^ C1
                k = K_left[0]
            elif j < 32:
                f = (A1 & B1) | (~A1 & C1)
                k = K_left[1]
            elif j < 48:
                f = (A1 | ~B1) ^ C1
                k = K_left[2]
            elif j < 64:
                f = (A1 & C1) | (B1 & ~C1)
                k = K_left[3]
            else:
                f = A1 ^ (B1 | ~C1)
                k = K_left[4]
            temp = (ROL((A1 + f + X[r_left[j]] + k) & 0xffffffff, r1[j]) + E1) & 0xffffffff
            A1, E1, D1, C1, B1 = E1, D1, ROL(C1, 10), B1, temp

            # Right line
            if j < 16:
                f = A2 ^ (B2 | ~C2)
                k = K_right[0]
            elif j < 32:
                f = (A2 & C2) | (B2 & ~C2)
                k = K_right[1]
            elif j < 48:
                f = (A2 | ~B2) ^ C2
                k = K_right[2]
            elif j < 64:
                f = (A2 & B2) | (~A2 & C2)
                k = K_right[3]
            else:
                f = A2 ^ B2 ^ C2
                k = K_right[4]
            temp = (ROL((A2 + f + X[r_right[j]] + k) & 0xffffffff, r2[j]) + E2) & 0xffffffff
            A2, E2, D2, C2, B2 = E2, D2, ROL(C2, 10), B2, temp

        # Combine results from both lines
        T = (h1 + C1 + D2) & 0xffffffff
        h1 = (h2 + D1 + E2) & 0xffffffff
        h2 = (h3 + E1 + A2) & 0xffffffff
        h3 = (h4 + A1 + B2) & 0xffffffff
        h4 = (h0 + B1 + C2) & 0xffffffff
        h0 = T

    # Produce the final hash value as little-endian 20-byte digest.
    return struct.pack('<5I', h0, h1, h2, h3, h4)


# --- Example usage ---
if __name__ == '__main__':
    # Test with a known input
    test_data = b"hello"
    digest = ripemd160(test_data)
    print("RIPEMD-160(hello) =", digest.hex())
