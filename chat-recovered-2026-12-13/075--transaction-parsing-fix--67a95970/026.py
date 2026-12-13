# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Transaction Parsing Fix
# Conversation ID: 67a95970-cd34-8004-adf9-17549e5fa6c5
# Created: 2025-02-10T01:42:09.015417+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1908--transaction-parsing-fix--67a95970-cd34-8004-adf9-17549e5fa6c5/100.py  SHA256: bfb77ef1030397a60e98b1601f196c6111a227e1fd31d12ee07841b5e22bcba2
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
        
            combined = (TXID_integer * i) mod 2^256
            candidate = (combined)^3 mod ORDER
        
        Then, we mask (extract) only the right-most i bits.
        """
        txid_int = int(txid_hex, 16)
        for i in range(start, end + 1):
            combined = (txid_int * i) % (2**256)
            candidate = pow(combined, 3, ORDER)
            # Full candidate key as a 256-bit hex string (64 hex digits, padded with zeros)
            full_hex = hex(candidate)[2:].zfill(64)
            # Extract the least-significant i bits using a bit mask:
            extracted = self.extract_bits(candidate, i)
            print(f"Index {i}: Full Candidate Key = 0x{full_hex}, Extracted {i}-bit = 0x{extracted}")

    def extract_bits(self, candidate_key: int, bit_count: int) -> str:
        """
        Extract the least-significant 'bit_count' bits from a 256-bit candidate key.
        This is equivalent to computing candidate_key mod (2^bit_count).
        """
        mask = (1 << bit_count) - 1
        ls_bits = candidate_key & mask
        return hex(ls_bits)[2:]

if __name__ == "__main__":
    analyzer = BitcoinTransactionAnalyzer()
    # Use the official Puzzle 67 TXID (hex) from our data:
    txid_hex = "a744a35a77e8b3279f18bcad417337b1497ef78e07ff47a38888fd219a721b37"
    # Run the puzzle solver for every index from 1 to 160.
    analyzer.run_puzzle_for_all_indices(txid_hex, 1, 160)
