# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Transaction Parsing Fix
# Conversation ID: 67a95970-cd34-8004-adf9-17549e5fa6c5
# Created: 2025-02-10T01:42:09.015417+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1908--transaction-parsing-fix--67a95970-cd34-8004-adf9-17549e5fa6c5/096.py  SHA256: 00b4aca46ad3cb0c8e0ac2588079daed45d8f342c9d1f27ac3bdaad4171de3ca
import hashlib
from secp256k1 import ECDSA

# Manually define the secp256k1 curve order:
ORDER = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

class BitcoinTransactionAnalyzer:
    def __init__(self):
        self.ecdsa = ECDSA()

    def run_puzzle_for_all_indices(self, txid_hex: str, start: int, end: int) -> None:
        """
        For a given TXID (hex), compute the candidate private key for every index from start to end.
        For each index i, the arithmetic is:
        
            combined = (txid_int * i) mod 2^256
            candidate = (combined)^3 mod ORDER
        
        Additionally, we extract the least-significant 67 bits (candidate mod 2^67).
        The function prints the full candidate key (256-bit, padded to 64 hex digits) 
        and the extracted 67-bit value for each index.
        """
        txid_int = int(txid_hex, 16)
        for i in range(start, end + 1):
            combined = (txid_int * i) % (2**256)
            candidate = pow(combined, 3, ORDER)
            full_hex = hex(candidate)[2:].zfill(64)
            extracted = self.extract_67_bit_key(candidate)
            print(f"Index {i}: Full Candidate Key = 0x{full_hex}, Extracted 67-bit = 0x{extracted}")

    def extract_67_bit_key(self, candidate_key: int) -> str:
        """
        Extract the least-significant 67 bits from a 256-bit candidate key.
        We compute candidate_key mod 2^67 and return the result in hexadecimal.
        """
        ls67 = candidate_key % (2**67)
        return hex(ls67)[2:]

if __name__ == "__main__":
    analyzer = BitcoinTransactionAnalyzer()
    # Use the official Puzzle 67 TXID (hex) from our data.
    txid_hex = "a744a35a77e8b3279f18bcad417337b1497ef78e07ff47a38888fd219a721b37"
    # Run the puzzle solver for every index from 1 to 160.
    analyzer.run_puzzle_for_all_indices(txid_hex, 1, 160)
