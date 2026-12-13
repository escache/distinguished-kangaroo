# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Transaction Parsing Fix
# Conversation ID: 67a95970-cd34-8004-adf9-17549e5fa6c5
# Created: 2025-02-10T01:42:09.015417+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1908--transaction-parsing-fix--67a95970-cd34-8004-adf9-17549e5fa6c5/087.py  SHA256: 5e17da97be0444a00ed956055e6929070dc24c08154e8b2fdb39de4dffd6f69d
import hashlib
from secp256k1 import PublicKey, ECDSA

# Manually define the secp256k1 curve order:
ORDER = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

# For our purposes we only need the portion of the code that runs the arithmetic.
class BitcoinTransactionAnalyzer:
    def __init__(self):
        # If you are not using bitcoinutils.setup in your environment,
        # you can comment out the following line.
        # (It’s included here because it is in the full puzzle code.)
        # from bitcoinutils.setup import setup; setup('mainnet')
        self.ecdsa = ECDSA()

    def run_puzzle_for_all_indices(self, txid_hex: str, start: int, end: int) -> None:
        """
        For a given TXID (hex), compute and print the candidate private key for every index from start to end.
        For each index i, the algorithm is:
        
            combined = (txid_int * i) mod 2^256
            candidate_private_key = (combined)^3 mod ORDER
        
        Additionally, we extract the least-significant 67 bits (by candidate mod 2^67).
        """
        txid_int = int(txid_hex, 16)
        for i in range(start, end + 1):
            combined = (txid_int * i) % (2**256)
            candidate = pow(combined, 3, ORDER)
            # Full candidate key as a 256-bit (64 hex digits) string
            full_hex = hex(candidate)[2:].zfill(64)
            # Extract the least-significant 67 bits
            extracted = hex(candidate % (2**67))[2:]
            print(f"Index {i}: Full Candidate Key = {full_hex}, Extracted 67-bit = {extracted}")

def main():
    analyzer = BitcoinTransactionAnalyzer()
    # Official Puzzle TXID from our Bitcoin Puzzle 67 data:
    txid_hex = "a744a35a77e8b3279f18bcad417337b1497ef78e07ff47a38888fd219a721b37"
    # Loop over indices 1 through 160 and print results:
    analyzer.run_puzzle_for_all_indices(txid_hex, 1, 160)

if __name__ == "__main__":
    main()
