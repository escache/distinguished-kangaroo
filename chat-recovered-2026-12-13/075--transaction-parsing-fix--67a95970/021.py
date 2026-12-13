# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Transaction Parsing Fix
# Conversation ID: 67a95970-cd34-8004-adf9-17549e5fa6c5
# Created: 2025-02-10T01:42:09.015417+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1908--transaction-parsing-fix--67a95970-cd34-8004-adf9-17549e5fa6c5/090.py  SHA256: 56bfd13c45529a0ee54f350281ff63e3685cbf2009020bbf4864fc2402fb546d
import hashlib
from secp256k1 import ECDSA

# Manually define the secp256k1 curve order:
ORDER = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

class BitcoinTransactionAnalyzer:
    def __init__(self):
        # Initialize our ECDSA context (not used in the arithmetic here, but part of our full puzzle code)
        self.ecdsa = ECDSA()

    def run_puzzle_for_all_indices(self, txid_hex: str, start: int, end: int) -> dict:
        """
        For a given TXID (hex), compute the candidate private key for every index from start to end.
        For each index i, the arithmetic is as follows:
        
            combined = (TXID_integer * i) mod 2^256
            candidate_private_key = (combined)^3 mod ORDER
        
        Additionally, we extract the least-significant 67 bits (by candidate mod 2^67).
        
        The method prints the full candidate key (padded to 64 hex digits) and the extracted 67-bit value,
        and returns a dictionary mapping each index to these values.
        """
        txid_int = int(txid_hex, 16)
        results = {}
        for i in range(start, end + 1):
            # Multiply the TXID integer by the index and reduce modulo 2^256:
            combined = (txid_int * i) % (2**256)
            # Cube the combined value and reduce modulo the curve order:
            candidate = pow(combined, 3, ORDER)
            # Convert the candidate to a 256-bit hex string (64 hex digits, padded with zeros)
            full_hex = hex(candidate)[2:].zfill(64)
            # Extract the least-significant 67 bits (as a hex string, no extra padding)
            extracted = self.extract_67_bit_key(candidate)
            results[i] = {"full": full_hex, "67_bit": extracted}
            print(f"Index {i}: Full Candidate Key = {full_hex}, Extracted 67-bit = {extracted}")
        return results

    def extract_67_bit_key(self, candidate_key: int) -> str:
        """
        Extract the least-significant 67 bits from a 256-bit candidate key.
        (Since 2^67 does not align on a nibble boundary, we simply compute candidate_key mod 2^67.)
        """
        ls67 = candidate_key % (2**67)
        return hex(ls67)[2:]

if __name__ == "__main__":
    analyzer = BitcoinTransactionAnalyzer()
    # Example TXID from Puzzle 67 (as a hex string)
    txid_hex = "a744a35a77e8b3279f18bcad417337b1497ef78e07ff47a38888fd219a721b37"
    # Loop over every index from 1 to 160 and print the results.
    all_results = analyzer.run_puzzle_for_all_indices(txid_hex, 1, 160)
