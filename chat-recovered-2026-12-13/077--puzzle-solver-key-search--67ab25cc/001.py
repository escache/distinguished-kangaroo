# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Puzzle Solver Key Search
# Conversation ID: 67ab25cc-c094-8004-9cb5-33116a3ef2f3
# Created: 2025-02-11T10:26:21.084425+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1913--puzzle-solver-key-search--67ab25cc-c094-8004-9cb5-33116a3ef2f3/001.py  SHA256: 882cb9eed8e277af61b6738a554c3bb6df1b4ea56369c86ba3670207098e12f6
#!/usr/bin/env python3
"""
Combined Puzzle Solver:
 – For indices 1 to 66 the solver computes a candidate from a transaction ID,
   then – for each offset and constant – adds them, masks out the insignificant bits
   (keeping only the lowest N hex digits, where N is taken from the known solution for that index
   or approximated from the index number), and then validates the candidate.
 – For indices ≥67 the solver uses a genetic algorithm (with several mutation, crossover,
   and fitness‐evaluation routines) to “evolve” a candidate key that produces the expected Bitcoin
   (compressed) address.
 
NOTE: This is just one example of how you might “combine” and “alter” the two approaches.
"""

import math
import hashlib
import random
import logging
import base58
import binascii
from collections import defaultdict
from typing import Dict, List, Optional, Tuple
import numpy as np

# We assume these modules exist.
from pattern_predictor import (
    KNOWN_SOLUTIONS,
    analyze_growth_patterns,
    predict_next_value,
    validate_prediction,
    find_chain_patterns
)
from bitcoin_address import (
    validate_private_key,  # Should check the derived Bitcoin address against an expected compressed address.
    EXPECTED_ADDRESSES
)
from Crypto.Hash import RIPEMD160
from pathlib import Path

# Configure logging (both to file and console)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('puzzle_solver.log'),
        logging.StreamHandler()
    ]
)

class PuzzleSolver:
    def __init__(self, index: int = 67):
        """
        Initialize the puzzle solver.

        For indices 1..66 we use the known “brute–force” solutions dictionary.
        For index 67 and above we also set target Bitcoin address information and
        load a candidate sequence (for the genetic algorithm).
        """
        # Known solutions for indices 1 to 66 (stored as full 256–bit numbers with
        # only the low–order (significant) digits nonzero)
        self.solutions: Dict[int, int] = {
            1:  0x0000000000000000000000000000000000000000000000000000000000000001,
            2:  0x0000000000000000000000000000000000000000000000000000000000000003,
            3:  0x0000000000000000000000000000000000000000000000000000000000000007,
            4:  0x0000000000000000000000000000000000000000000000000000000000000008,
            5:  0x0000000000000000000000000000000000000000000000000000000000000015,
            6:  0x0000000000000000000000000000000000000000000000000000000000000031,
            7:  0x000000000000000000000000000000000000000000000000000000000000004c,
            8:  0x00000000000000000000000000000000000000000000000000000000000000e0,
            9:  0x00000000000000000000000000000000000000000000000000000000000001d3,
            10: 0x0000000000000000000000000000000000000000000000000000000000000202,
            11: 0x0000000000000000000000000000000000000000000000000000000000000483,
            12: 0x0000000000000000000000000000000000000000000000000000000000000a7b,
            13: 0x0000000000000000000000000000000000000000000000000000000000001460,
            14: 0x0000000000000000000000000000000000000000000000000000000000002930,
            15: 0x00000000000000000000000000000000000000000000000000000000000068f3,
            16: 0x000000000000000000000000000000000000000000000000000000000000c936,
            17: 0x000000000000000000000000000000000000000000000000000000000001764f,
            18: 0x000000000000000000000000000000000000000000000000000000000003080d,
            19: 0x000000000000000000000000000000000000000000000000000000000005749f,
            20: 0x00000000000000000000000000000000000000000000000000000000000d2c55,
            21: 0x00000000000000000000000000000000000000000000000000000000001ba534,
            22: 0x00000000000000000000000000000000000000000000000000000000002de40f,
            23: 0x0000000000000000000000000000000000000000000000000000000000556e52,
            24: 0x0000000000000000000000000000000000000000000000000000000000dc2a04,
            25: 0x0000000000000000000000000000000000000000000000000000000001fa5ee5,
            26: 0x000000000000000000000000000000000000000000000000000000000340326e,
            27: 0x0000000000000000000000000000000000000000000000000000000006ac3875,
            28: 0x000000000000000000000000000000000000000000000000000000000d916ce8,
            29: 0x00000000000000000000000000000000000000000000000000000000017e2551e,
            30: 0x000000000000000000000000000000000000000000000000000000003d94cd64,
            31: 0x0000000000000000000000000000000000000000000000000000000075070a1a,
            32: 0x00000000000000000000000000000000000000000000000000000000efae164c,
            33: 0x0000000000000000000000000000000000000000000000000000000180788e47,
            34: 0x0000000000000000000000000000000000000000000000000000000236fb6d5a,
            35: 0x00000000000000000000000000000000000000000000000000000004aed21170,
            36: 0x00000000000000000000000000000000000000000000000000000009de820a7c,
            37: 0x0000000000000000000000000000000000000000000000000000001757756a93,
            38: 0x00000000000000000000000000000000000000000000000000000022bd43c2e9,
            39: 0x000000000000000000000000000000000000000000000000000000750709e3f4,
            40: 0x00000000000000000000000000000000000000000000000000000efae164cb9e,
            41: 0x00000000000000000000000000000000000000000000000000001807883e47e3,
            42: 0x00000000000000000000000000000000000000000000000000002a221c58d8f,
            43: 0x00000000000000000000000000000000000000000000000000006bd3b27c591,
            44: 0x0000000000000000000000000000000000000000000000000000e02b35a358f,
            45: 0x0000000000000000000000000000000000000000000000000000122fca143c05,
            46: 0x00000000000000000000000000000000000000000000000000002ec18388d544,
            47: 0x00000000000000000000000000000000000000000000000000006cd610b53cba,
            48: 0x000000000000000000000000000000000000000000000000000075070a1a009d,
            49: 0x000000000000000000000000000000000000000000000000000efae164cb9e3,
            50: 0x000000000000000000000000000000000000000000000000000180788e47e32,
            51: 0x000000000000000000000000000000000000000000000000000236fb6d5ad1f,
            52: 0x000000000000000000000000000000000000000000000000000efae164cb9e3c,
            53: 0x000000000000000000000000000000000000000000000000000180788e47e326c,
            54: 0x000000000000000000000000000000000000000000000000000236fb6d5ad1f43,
            55: 0x0000000000000000000000000000000000000000000000000006abe1f9b67e114,
            56: 0x0000000000000000000000000000000000000000000000000009d18b63ac4ffdf,
            57: 0x0000000000000000000000000000000000000000000000000001eb25c90795d61c,
            58: 0x0000000000000000000000000000000000000000000000000002c675b852189a21,
            59: 0x0000000000000000000000000000000000000000000000000007496cbb87cab44f,
            60: 0x000000000000000000000000000000000000000000000000000fc07a1825367bbe,
            61: 0x00000000000000000000000000000000000000000000000000013c96a3742f64906,
            62: 0x000000000000000000000000000000000000000000000000000363d541eb611abee,
            63: 0x0000000000000000000000000000000000000000000000000007cce5efdaccf6808,
            64: 0x000000000000000000000000000000000000000000000000000f7051f27b09112d4,
            65: 0x0000000000000000000000000000000000000000000000000001a838b13505b26867,
            66: 0x0000000000000000000000000000000000000000000000000002832ed74f2b5e35ee
        }
        # For the “brute–force” method we also use a transaction id and the elliptic curve order:
        self.txid = "08389f34c98c606322740c0be6a7125d9860bb8d5cb182c02f98461e5fa6cd15"
        self.order = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
        self.chain_modulus = 2 ** 256

        # For indices ≥67 (or any not in self.solutions) we also set a target Bitcoin address.
        # (We assume EXPECTED_ADDRESSES[index] is defined in bitcoin_address.)
        self.index = index
        if self.index >= 67:
            self.target_address = EXPECTED_ADDRESSES.get(self.index, "")
            self.target_hash160 = ""  # Alternatively, load the expected hash160 if available.
            # For the genetic algorithm we also load a “sequence” file:
            self.sequence: List[int] = self.load_sequence()
        else:
            self.target_address = ""
            self.target_hash160 = ""
            self.sequence = []
        
        # Directory for output (used by GA part)
        self.output_dir = Path('output')
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # For GA statistics (only used for indices ≥67)
        self.total_candidates_checked = 0
        self.total_generations = 0
        self.best_fitness_overall = float('-inf')
        self.seen_addresses = set()
        self.stagnation_counter = 0

        logging.info(f"PuzzleSolver initialized for index {self.index}")
        if self.index >= 67:
            logging.info(f"Target Bitcoin address: {self.target_address}")

    # ---------------------------
    # SIMPLE BRUTE–FORCE FUNCTIONS
    # ---------------------------
    def compute_candidate(self, index: int) -> int:
        """
        Compute a candidate key from the txid and the given index.
        (This candidate is later “tweaked” by shifting and adding a constant.)
        """
        txid_int = int(self.txid, 16)
        combined = (txid_int * index) % self.chain_modulus
        # Raise to the 3rd power modulo the curve order.
        return pow(combined, 3, self.order)

    def validate_value(self, index: int, value: int, prev_val: int) -> bool:
        """
        Validate that the candidate (after masking) is acceptable.
         - It must be > 0.
         - Its binary length must be between 1 and 256.
         - For known indices, it must exactly equal the known solution.
         - It must produce the expected Bitcoin address via validate_private_key.
        """
        if value <= 0:
            return False

        binary = bin(value)[2:]
        if len(binary) < 1 or len(binary) > 256:
            return False

        # For known solutions, check that the masked value equals the expected key.
        if index in self.solutions:
            expected = self.solutions[index]
            if value != expected:
                # For debugging purposes, we print a warning.
                print(f"Warning: For index {index}, candidate {hex(value)} does not equal expected {hex(expected)}")
                return False
            # Also verify via the Bitcoin address validator.
            if not validate_private_key(value, index):
                print(f"Warning: Bitcoin address validation failed for index {index} on value {hex(value)}")
                return False
            print(f"Successfully validated solution for index {index}")
            return True
        else:
            # For indices not in the known solutions (e.g. index >=67) we can add extra checks.
            # For example, you might check that the growth in ones compared to prev_val is reasonable.
            prev_ones = bin(prev_val).count('1')
            curr_ones = binary.count('1')
            if curr_ones <= prev_ones:
                return False
            # And we check the Bitcoin address (if available)
            if self.target_address and not validate_private_key(value, index):
                print(f"Warning: Bitcoin address validation failed for index {index} on value {hex(value)}")
                return False
        return True

    def find_solution_brute_force(self, index: int, prev_val: int) -> Optional[int]:
        """
        Try every offset and constant combination to find a candidate key that,
        when masked to keep only its “significant” (right–most) hex digits, is valid.
        
        The mask is determined as follows:
          – If a known solution exists (in self.solutions), we take the length of its
            hex string (without the '0x' and any leading zeros) as the number of significant digits.
          – Otherwise we approximate the significant hex–digit length as ceil(index/4).
        """
        print(f"\nTrying to find solution for index {index}")
        print(f"Previous candidate: {hex(prev_val)}")
        
        if index in self.solutions:
            expected = self.solutions[index]
            expected_hex = hex(expected)[2:].lstrip("0")
            if not expected_hex:
                expected_hex = "0"
            sig_length = len(expected_hex)
        else:
            # Approximate: since one hex digit represents 4 bits, we use ceil(index/4)
            sig_length = math.ceil(index / 4)
        
        mask = (1 << (4 * sig_length)) - 1  # This mask keeps only the lowest (4*sig_length) bits
        
        # Choose constant ranges (narrower for lower indices)
        if index > 66:
            min_constant = -1000000
            max_constant = 1000000
        else:
            min_constant = -5000
            max_constant = 5000

        constant_range = range(min_constant, max_constant + 1)
        total_constants = len(constant_range)

        for offset in range(256):
            shifted = prev_val >> offset
            print(f"\nOffset {offset}: Shifted = {hex(shifted)}")
            # Uncomment the next line if you wish to see the constant range details.
            # print(f"Constant range: {min_constant} to {max_constant}")
            for i, constant in enumerate(constant_range):
                if i % 1000 == 0:
                    print(f"Trying constant {constant} ({i}/{total_constants})")
                candidate = shifted + constant
                # Now mask the candidate so that only the right–most (significant) hex digits remain.
                candidate_masked = candidate & mask
                if self.validate_value(index, candidate_masked, prev_val):
                    print(f"\nFound solution for index {index}!")
                    print(f"Offset: {offset}")
                    print(f"Constant: {constant}")
                    print(f"Masked Value: {hex(candidate_masked)}")
                    return candidate_masked

        print(f"No solution found for index {index}")
        return None

    def solve_next(self, index: int) -> Optional[int]:
        """Solve for the next index using the compute_candidate and brute–force search."""
        candidate = self.compute_candidate(index)
        solution = self.find_solution_brute_force(index, candidate)
        if solution and self.validate_value(index, solution, candidate):
            self.solutions[index] = solution
            return solution
        return None

    def solve_range(self, start: int, end: int) -> Dict[int, int]:
        """Solve a range of indices using the brute–force method."""
        new_solutions = {}
        print(f"\nSolving indices {start} to {end}")
        for index in range(start, end + 1):
            print(f"\nTrying index {index}")
            solution = self.solve_next(index)
            if solution:
                new_solutions[index] = solution
                print(f"Found solution for index {index}: {hex(solution)}")
            else:
                print(f"Failed to find solution for index {index}")
                break
        return new_solutions

    def solve_all(self) -> Dict[int, int]:
        """
        Attempt to solve all indices up to 160.
         (For indices 1..66 the known solutions are already stored.)
         This function will try to extend the sequence.
        """
        current_index = max(self.solutions.keys()) + 1
        while current_index <= 160:
            new_solutions = self.solve_range(current_index, min(current_index + 9, 160))
            if not new_solutions:
                break
            current_index = max(new_solutions.keys()) + 1
        return self.solutions

    # ---------------------------
    # GENETIC ALGORITHM (for index >=67)
    # ---------------------------
    def load_sequence(self) -> List[int]:
        """Load a sequence of candidate numbers from a file (if available)."""
        try:
            with open('sequence.txt', 'r') as f:
                lines = f.readlines()
            sequence = []
            for line in lines:
                value = line.strip()
                if value.startswith('0x'):
                    value = value[2:]
                value = ''.join(c for c in value if c in '0123456789abcdefABCDEF')
                if value:
                    num = int(value, 16)
                    # Ensure the number is 67 bits by forcing the MSB to 1
                    if num.bit_length() < 67:
                        num |= (1 << 66)
                    sequence.append(num)
            logging.info(f"Loaded and expanded {len(sequence)} sequence values to 67 bits")
            return sequence
        except Exception as e:
            logging.error(f"Error loading sequence: {str(e)}")
            return []

    def ripemd160(self, data: bytes) -> bytes:
        """Compute the RIPEMD160 hash using pycryptodome."""
        h = RIPEMD160.new()
        h.update(data)
        return h.digest()

    def pubkey_to_address(self, pubkey_hex: str) -> str:
        """Convert a public key (hex) to a Bitcoin address (Base58Check)."""
        sha256_hash = hashlib.sha256(bytes.fromhex(pubkey_hex)).digest()
        ripemd160_hash = self.ripemd160(sha256_hash)
        versioned_hash = b'\x00' + ripemd160_hash
        checksum = hashlib.sha256(hashlib.sha256(versioned_hash).digest()).digest()[:4]
        binary_address = versioned_hash + checksum
        address = base58.b58encode(binary_address).decode('utf-8')
        return address

    def make_initial_prediction(self) -> Optional[int]:
        """
        Make an initial prediction from the loaded sequence.
        For simplicity we use a basic linear extrapolation from the last few values.
        """
        if not self.sequence or len(self.sequence) < 2:
            return None
        last_values = self.sequence[-3:]
        diff = last_values[-1] - last_values[-2]
        prediction = last_values[-1] + diff
        # Ensure the prediction is 67–bit by forcing the MSB.
        if prediction.bit_length() < 67:
            prediction |= (1 << 66)
        logging.info(f"Initial prediction (linear extrapolation): {prediction}")
        return prediction

    def evaluate_fitness(self, candidate: int) -> float:
        """
        A simple fitness function that favors candidates whose (quick–filtered) hash160
        (of the candidate’s public key) matches the expected prefix from the target address.
        (This example awards extra points if the first few characters match.)
        """
        try:
            hex_str = format(candidate, 'x').zfill(64)
            pubkey_hex = '04' + hex_str
            sha256_hash = hashlib.sha256(bytes.fromhex(pubkey_hex)).digest()
            ripemd160_hash = self.ripemd160(sha256_hash)
            hash160_hex = ripemd160_hash.hex()
            fitness = 0.0
            # Compare the first 3–4 characters (this is just an example)
            target = EXPECTED_ADDRESSES.get(self.index, "")  # target compressed address
            if target:
                matching = sum(1 for a, b in zip(hash160_hex, target) if a == b)
                fitness = matching / len(target)
            return fitness
        except Exception as e:
            logging.error(f"Error evaluating fitness: {str(e)}")
            return float('-inf')

    def quick_filter(self, candidate: int) -> bool:
        """
        A quick check for the candidate.
         – Ensures candidate is 67–bit.
         – Checks that its derived Bitcoin address’s hash160 begins with the target prefix.
        """
        if candidate.bit_length() != 67:
            return False
        hex_str = format(candidate, 'x').zfill(64)
        pubkey_hex = '04' + hex_str
        try:
            sha256_hash = hashlib.sha256(bytes.fromhex(pubkey_hex)).digest()
            ripemd160_hash = self.ripemd160(sha256_hash)
            hash160_hex = ripemd160_hash.hex()
            # For example, require that the first 3 hex digits match the target (if known)
            target = self.target_hash160
            if target and not hash160_hex.startswith(target[:3]):
                return False
            return True
        except Exception:
            return False

    def mutate_value(self, value: int, mutation_rate: float) -> int:
        """Apply a mutation to the candidate value by flipping bits with a given rate."""
        binary = list(format(value, '067b'))
        for i in range(67):
            if random.random() < mutation_rate * (1 - i / 67):
                binary[i] = '1' if binary[i] == '0' else '0'
        mutated = int(''.join(binary), 2)
        mutated |= (1 << 66)  # Ensure MSB is 1.
        return mutated

    def crossover(self, parent1: int, parent2: int) -> int:
        """Perform a multi–point crossover between two parent values."""
        bin1 = format(parent1, '067b')
        bin2 = format(parent2, '067b')
        num_points = random.randint(2, 4)
        points = sorted(random.sample(range(1, 66), num_points))
        child_bin = ""
        start = 0
        use_parent1 = True
        for point in points + [67]:
            if use_parent1:
                child_bin += bin1[start:point]
            else:
                child_bin += bin2[start:point]
            start = point
            use_parent1 = not use_parent1
        child = int(child_bin, 2)
        child |= (1 << 66)
        return child

    def tournament_select(self, fitness_scores: List[Tuple[int, float]], tournament_size: int = 5) -> int:
        """Select a candidate by tournament selection from the list of (candidate, fitness) pairs."""
        tournament = random.sample(fitness_scores, min(tournament_size, len(fitness_scores)))
        return max(tournament, key=lambda x: x[1])[0]

    def evolve_prediction(self, base_prediction: int, max_generations: int = 2000) -> Optional[int]:
        """
        Evolve a candidate starting from base_prediction using a genetic algorithm.
        The candidate must eventually pass quick_filter and validate via validate_private_key.
        """
        population_size = 2000
        elite_size = 200
        mutation_rate = 0.1

        # Generate an initial population
        population = []
        attempts = 0
        while len(population) < population_size and attempts < population_size * 3:
            candidate = self.mutate_value(base_prediction, mutation_rate * random.random())
            if self.quick_filter(candidate):
                population.append(candidate)
            attempts += 1

        best_candidate = None
        best_fitness = float('-inf')
        generation = 0

        while generation < max_generations:
            generation += 1
            self.total_generations += 1
            fitness_scores = []
            for candidate in population:
                self.total_candidates_checked += 1
                fitness = self.evaluate_fitness(candidate)
                fitness_scores.append((candidate, fitness))
                if validate_private_key(candidate, self.index):
                    logging.info(f"Found valid candidate after {generation} generations: {hex(candidate)}")
                    return candidate
                if fitness > best_fitness:
                    best_fitness = fitness
                    best_candidate = candidate

            fitness_scores.sort(key=lambda x: x[1], reverse=True)
            new_population = [score[0] for score in fitness_scores[:elite_size]]
            while len(new_population) < population_size:
                parent1 = self.tournament_select(fitness_scores)
                parent2 = self.tournament_select(fitness_scores)
                child = self.crossover(parent1, parent2)
                if random.random() < mutation_rate:
                    child = self.mutate_value(child, mutation_rate)
                if self.quick_filter(child):
                    new_population.append(child)
            population = new_population

            if generation % 10 == 0:
                logging.info(f"Generation {generation}: Best fitness = {best_fitness:.6f}")

        return best_candidate

    def save_result(self, result: int) -> None:
        """Save the successful result to an output file."""
        try:
            hex_str = format(result, 'x').zfill(64)
            pubkey_hex = '04' + hex_str
            address = self.pubkey_to_address(pubkey_hex)
            hash160 = ""  # Optionally, compute the hash160 string.
            prediction_file = self.output_dir / 'index_{}_prediction.txt'.format(self.index)
            with open(prediction_file, 'w') as f:
                f.write("=== SOLUTION FOUND ===\n\n")
                f.write("Private Key:\n")
                f.write(f"Decimal: {result}\n")
                f.write(f"Hex: {hex_str}\n")
                f.write(f"Binary: {format(result, '067b')}\n\n")
                f.write("Public Key Information:\n")
                f.write(f"Public Key: {pubkey_hex}\n")
                f.write(f"Bitcoin Address: {address}\n")
                f.write(f"\nFound after {self.total_generations} generations\n")
                f.write(f"Total candidates checked: {self.total_candidates_checked}\n")
            logging.info(f"Results saved to {prediction_file}")
        except Exception as e:
            logging.error(f"Error saving result: {str(e)}")

    # ---------------------------
    # MAIN SOLVE FUNCTION
    # ---------------------------
    def solve(self) -> Optional[int]:
        """
        Main solving routine.
         – For indices ≤66, use the brute–force (offset/constant plus masking) method.
         – For indices ≥67, use the genetic algorithm evolution.
        """
        if self.index <= 66:
            sol = self.solve_next(self.index)
            if sol:
                logging.info(f"Solution for index {self.index}: {hex(sol)}")
            else:
                logging.warning(f"No solution found for index {self.index}")
            return sol
        else:
            # For index ≥67, first try to generate an initial prediction.
            initial_prediction = self.make_initial_prediction()
            if initial_prediction is None:
                logging.error("Could not generate an initial prediction for the genetic algorithm.")
                return None
            final_prediction = self.evolve_prediction(initial_prediction)
            if final_prediction and validate_private_key(final_prediction, self.index):
                self.save_result(final_prediction)
                return final_prediction
            else:
                logging.warning("Could not determine a valid prediction via evolution.")
                return None

# ---------------------------
# MAIN ENTRY POINT
# ---------------------------
def main():
    # For example, try to solve index 5 using the brute–force method:
    logging.info("Starting PuzzleSolver for index 5 (brute–force search)")
    solver1 = PuzzleSolver(index=5)
    sol1 = solver1.solve()
    if sol1:
        print(f"Index 5 solution: {hex(sol1)}")
    else:
        print("No solution found for index 5.")

    # For a higher index (e.g. index 67), use the GA–based method.
    logging.info("Starting PuzzleSolver for index 67 (genetic algorithm)")
    solver2 = PuzzleSolver(index=67)
    sol2 = solver2.solve()
    if sol2:
        print(f"Index 67 solution: {hex(sol2)}")
    else:
        print("No solution found for index 67.")

if __name__ == '__main__':
    main()
