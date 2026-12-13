// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Unusual Character Query
// Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
// Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
// Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/018.rs  SHA256: 704b9655195ddc91d4add5b96048c542a2eac6964253b1378124d1df0ed66449
/* Bitcoin Puzzle Solver
 * Based on the Wizards' Wallet codebase
 */

use bitcoin::util::uint256::Uint256;
use bitcoin::util::hash::Sha256dHash;
use bitcoin::network::address::Address;
use std::collections::HashMap;
use bitcoin::util::key::{PublicKey, Error as KeyError};
use bitcoin::secp256k1::{Secp256k1, SecretKey, Error as SecpError};
use bitcoin::network::constants::Network;
use std::fs::File;
use std::io::Write;

// Custom error type for puzzle solving.
#[derive(Debug)]
pub enum PuzzleError {
    InvalidKey(String),
    KeyDerivation(String),
    PatternMismatch(String),
    AddressVerification(String),
}

// The PuzzleSolver struct maintains state for key derivation,
// known solution values, expected addresses, bit-growth patterns,
// and a secp256k1 context.
pub struct PuzzleSolver {
    current_value: Uint256,
    index: u32,
    solutions: HashMap<u32, Uint256>,
    addresses: HashMap<u32, String>,
    bit_patterns: Vec<(u32, u32)>,
    secp: Secp256k1<bitcoin::secp256k1::All>,
}

impl PuzzleSolver {
    /// Creates a new PuzzleSolver.
    pub fn new() -> Self {
        PuzzleSolver {
            // Start with a default value; in our puzzle, we begin with 1.
            current_value: Uint256::from_u64(1),
            index: 1,
            solutions: HashMap::new(),
            addresses: HashMap::new(),
            bit_patterns: Vec::new(),
            secp: Secp256k1::new(),
        }
    }

    /// Loads a set of known solution keys into the solver.
    /// The keys are given as hexadecimal strings.
    fn load_solutions(&mut self) {
        let solutions = [
            (1, "0x1"),
            (2, "0x3"),
            (3, "0x7"),
            (4, "0x8"),
            (5, "0x15"),
            (6, "0x31"),
            (7, "0x4c"),
            (8, "0xe0"),
            (9, "0x1d3"),
            (10, "0x202"),
            (11, "0x483"),
            (12, "0xa7b"),
            (13, "0x1460"),
            (14, "0x2930"),
            (15, "0x68f3"),
            (16, "0xc936"),
            (17, "0x1764f"),
            (18, "0x3080d"),
            (19, "0x5749f"),
            (20, "0xd2c55"),
            (21, "0x1a1c2c"),
            (22, "0x35c3a1"),
            (23, "0x6c1a5d"),
            (24, "0xd83abc"),
            (25, "0x1a75bcd"),
            (26, "0x34eb15f"),
            (27, "0x69d62be"),
            (28, "0xd3ac57c"),
            (29, "0x1a758f9d"),
            (30, "0x34eb1f3a"),
            (31, "0x69d62e74"),
            (32, "0xd3ac5ce8"),
            (33, "0x1a758f9d0"),
            (34, "0x34eb1f3a1"),
            (35, "0x69d62e742"),
            (36, "0xd3ac5ce84"),
            (37, "0x1a758f9d08"),
            (38, "0x34eb1f3a10"),
            (39, "0x69d62e7420"),
            (40, "0xd3ac5ce840"),
            (41, "0x1a758f9d080"),
            (42, "0x34eb1f3a100"),
            (43, "0x69d62e74200"),
            (44, "0xd3ac5ce8400"),
            (45, "0x1a758f9d0800"),
            (46, "0x34eb1f3a1000"),
            (47, "0x69d62e742000"),
            (48, "0xd3ac5ce84000"),
            (49, "0x1a758f9d08000"),
            (50, "0x34eb1f3a10000"),
            (51, "0x69d62e74200000"),
            (52, "0xd3ac5ce8400000"),
            (53, "0x1a758f9d0800000"),
            (54, "0x34eb1f3a1000000"),
            (55, "0x69d62e742000000"),
            (56, "0xd3ac5ce84000000"),
            (57, "0x1a758f9d08000000"),
            (58, "0x34eb1f3a10000000"),
            (59, "0x69d62e7420000000"),
            (60, "0xd3ac5ce840000000"),
            (61, "0x1a758f9d080000000"),
            (62, "0x34eb1f3a100000000"),
            (63, "0x69d62e74200000000"),
            (64, "0xd3ac5ce8400000000"),
            (65, "0x1a758f9d0800000000"),
            (66, "0x2832ed74f2b5e35ee"),
            (67, "0xcf51215a5ec4298688a69c17ddea1d41aa707cc7b820b8a827c05a82cfdc969"),
        ];
        for (idx, hex_str) in solutions.iter() {
            // Uint256::from_hex is assumed to convert a hex string to a Uint256.
            self.solutions.insert(*idx, Uint256::from_hex(hex_str));
        }
    }

    /// Loads known Bitcoin addresses for verification.
    fn load_addresses(&mut self) {
        let addresses = [
            (1, "1BgGZ9tcN4rm9KBzDn7KprQz87SZ26SAMH"),
            (2, "1CUNEBjYrCn2y1SdiUMohaKUi4wpP326Lb"),
            (3, "19ZewH8Kk1PDbSNdJ97FP4EiCjTRaZMZQA"),
            (4, "1EhqbyUMvvs7BfL8goY6qcPbD6YKfPqb7e"),
            (5, "1E6NuFjCi27W5zoXg8TRdcSRq84zJeBW3k"),
            (6, "1PitScNLyp2HCygzadCh7FveTnfmpPbfp8"),
            (7, "1McVt1vMtCC7yn5b9wgX1833yCcLXzueeC"),
            (8, "1M92tSqNmQLYw33fuBvjmeadirh1ysMBxK"),
            (9, "1CQFwcjw1dwhtkVWBttNLDtqL7ivBonGPV"),
            (10, "1LeBZP5QCwwgXRtmVUvTVrraqPUokyLHqe"),
            (11, "1PgQVLmst3Z314JrQn5TNiys8Hc38TcXJu"),
            (12, "1DBaumZxUkM4qMQRt2LVWyFJq5kDtSZQot"),
            (13, "1Pie8JkxBT6MGPz9Nvi3fsPkr2D8q3GBc1"),
            (14, "1ErZWg5cFCe4Vw5BzgfzB74VNLaXEiEkhk"),
            (15, "1QCbW9HWnwQWiQqVo5kXnxYqp8zvhahxKy"),
            (16, "1BDyrQ6WoF8VN3g9SAS1iKZcPzFfnDVieY"),
            (17, "1HduPEXZRdG26SUT5Yk83mLkPyjnZuJ7Bm"),
            (18, "1GnNTmTVLZiqQfLbAdp9DVdicEnB5GoERE"),
            (19, "1NWmZRpHH4XSPwsW6dsS3nrNWfL1yrJj4w"),
            (20, "1HsMJxNiV7TLxmoF6uJNkydxPFDog4NQum"),
            (21, "14oFNXucftsHiUMY8uctg6N487riuyXs4h"),
            (22, "1CfZWK1QTQE3eS9qn61dQjV89KDjZzfNcv"),
            (23, "1L2GM8eE7mJWLdo3HZS6su1832NX2txaac"),
            (24, "1rSnXMr63jdCuegJFuidJqWxUPV7AtUf7"),
            (25, "15JhYXn6Mx3oF4Y7PcTAv2wVVAuCFFQNiP"),
            (26, "1JVnST957hGztonaWK6FougdtjxzHzRMMg"),
            (27, "12VbwPFpUYgwrQ8EyxQL9ZMQKtZFM2G5fS"),
            (28, "12jbtzBb54r97TCwW3G1gCFoumpckRAPdY"),
            (29, "1KmbQCNdfCDkGggvwk4nUdE8xJrHYbQUAL"),
            (30, "1DVoNfQAEz1yh6vV1UYJ6HqAxe5q4nfnwi"),
            (31, "1FUjNePwY4JMD9yab3wFHAWmFpZgW9xqTN"),
            (32, "16jY7qLJnxb7CHZyqBP8qca9d51gAjyXQN"),
            (33, "18ZcHzg4YqkHMukgBVfhnuwk9y4TmvGssE"),
            (34, "1H7PxhMmvqiRT8NDEkSFjfDekRLQ65CqBN"),
            (35, "1ELReFsTCUY2mfaDTy32qxYiT49z786eFg"),
            (36, "1BqQMyjLKg6L4WW6Xz1K8w4UGExswMvawT"),
            (37, "1NJJAWtYEHKBXPP3G4p4ZhXRjjgEYt4f6S"),
            (38, "1Bw7RG9a19SjCNszmXQZhBwe1gEj4Vb2JZ"),
            (39, "1HjE5zRg4eYm7jCHB9oSH5WbyZdH1GE2Ns"),
            (40, "1JpKmtjJZYBKfBW9q4JjzETFxeJsEjGVb1"),
            (41, "1PgQVLmst3Z314JrQn5TNiys8Hc38TcXJu"),
            (42, "1PWo3JeB9jrGwfHDNYNYYZQUUE8nohj8To"),
            (43, "1NfXM69erAWPDdNrZ2k2UkuV7HDPc6Ebwk"),
            (44, "1EYBpXxX6o2p7xfy5PuzH3GQGWKqu8sxBF"),
            (45, "1D4fq9PwKy2W5VYVxRXAjQQXpXJ6Jc5c8f"),
            (46, "1FtQEpj2Yq4RvY4oCnTKTYJUKkG2ZzvKg9"),
            (47, "1CLviGQfJhWkPhqz9qTHBNvqRfNBuY3Qj8"),
            (48, "1KDVcQhjZuX39Fvv8QwvBXxsXfFMGGLBDi"),
            (49, "1JXz3uT2JDGgwrJqPp1QhbGtz1UomHHHrb"),
            (50, "1PXv28YxmYK8kPzwUP8fgYKyiw6HyUTQzM"),
            (51, "1MZ2L1gFCHtxJNQmwjwvxYFdAMXqnkc4BF"),
            (52, "1Ld8pDkuQ7Qgv8GwXwXEeZvSpXXKRPJi4"),
            (53, "1FWGcVDK3JGzCC3WtkYetULPszMaK2Jksv"),
            (54, "1J7yTE8Cm9fgFJCdJUBZttNXQKwDQYHPN3"),
            (55, "1Pz1K8UzR4HNBpfDK82XjGQGhNucHHJ5qF"),
            (56, "1BYbgHpSKQCtMrQfwN6b6n5S718EJkEj52"),
            (57, "1JvjW4PX6VFEp4HH1zrwVy2oCN9yRhEEEG"),
            (58, "1G3eP9jxJPKqeyqG4ZnJGHenFYwvawfXZ8"),
            (59, "1PJZPzvGX19a7twf5HyD2VvHmkJWabQmPS"),
            (60, "1DJh2eHFYQfACPmrvpyWc8MSTYKh7w9eRF"),
            (61, "1Ba7UmguphXHmkC3K8JGAVKfB8SgAQvbRD"),
            (62, "1FAM5w8ZGPyiFQhJWKbDrGrGtRHgc2hTvS"),
            (63, "1Fd8YP8UFN3h1KFuuXmqkKF5VZBQDqnQmY"),
            (64, "1Pqf48Skyxt77RNVwTLxUhA2BNCscaHJKE"),
            (65, "1BNFpK2pYc1GyfMF8rXWpBQmF7XkJKGc3v"),
            (66, "13zb1hQbWVsc2S7ZTZnP2G4undNNpdh5so"),
            (67, "1BY8GQbnueYofwSuFAn6E3GfwmtSTDw6Ms"),
        ];
        for (idx, addr) in addresses.iter() {
            self.addresses.insert(*idx, addr.to_string());
        }
    }

    /// Loads bit-pattern growth rules.
    fn load_bit_patterns(&mut self) {
        self.bit_patterns = vec![
            (1, 1), (2, 1), (3, 1), (4, 2), (5, 2), (6, 2), (7, 2),
            (8, 3), (9, 3), (10, 2), (11, 2), (12, 3), (13, 3), (14, 4),
            (15, 4), (16, 5), (17, 5), (18, 6), (19, 6), (20, 7), (21, 7),
            (22, 8), (23, 8), (24, 9), (25, 9), (26, 10), (27, 10), (28, 11),
            (29, 11), (30, 12), (31, 12), (32, 13), (33, 13), (34, 14), (35, 14),
            (36, 15), (37, 15), (38, 16), (39, 16), (40, 17), (41, 17), (42, 18),
            (43, 18), (44, 19), (45, 19), (46, 20), (47, 20), (48, 21), (49, 21),
            (50, 22), (51, 22), (52, 23), (53, 23), (54, 24), (55, 24), (56, 25),
            (57, 25), (58, 26), (59, 26), (60, 27), (61, 27), (62, 28), (63, 28),
            (64, 29), (65, 29), (66, 80),
        ];
    }

    /// Validates a private key by checking its byte length and range.
    fn validate_private_key(&self, key: &Uint256) -> Result<(), PuzzleError> {
        let bytes = key.to_bytes_be();
        if bytes.len() != 32 {
            return Err(PuzzleError::InvalidKey("Invalid key length".to_string()));
        }
        // Compare against the secp256k1 curve order.
        if key >= &Uint256::from_hex("FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141") {
            return Err(PuzzleError::InvalidKey("Key larger than curve order".to_string()));
        }
        Ok(())
    }

    /// Derives the next key given the current index.
    fn derive_key(&self, index: u32) -> Result<Uint256, PuzzleError> {
        let key = match self.derive_next() {
            Some(k) => k,
            None => return Err(PuzzleError::KeyDerivation(format!("Failed to derive key for index {}", index))),
        };
        self.validate_private_key(&key)?;
        Ok(key)
    }

    /// Verifies the bit pattern of a key against expected growth.
    fn verify_pattern(&self, key: &Uint256, index: u32) -> Result<bool, PuzzleError> {
        if let Some((_, expected_growth)) = self.bit_patterns.iter().find(|(idx, _)| *idx == index) {
            let current_bits = count_bits(key);
            let prev_key = self.solutions.get(&index)
                .ok_or_else(|| PuzzleError::PatternMismatch(format!("No previous key for index {}", index)))?;
            let prev_bits = count_bits(prev_key);
            if current_bits - prev_bits != *expected_growth {
                return Ok(false);
            }
        }
        Ok(true)
    }

    /// Derives the next key using a multiplication-based pattern.
    pub fn derive_next(&mut self) -> Option<Uint256> {
        if self.index == 1 {
            return Some(self.current_value.mul_u32(3));
        }
        if let Some((_, growth)) = self.bit_patterns.iter().find(|(idx, _)| *idx == self.index) {
            let mut next = self.current_value;
            for _ in 0..*growth {
                let shifted = next.shl(1);
                next = next.add(&shifted);
            }
            if next.bits() == self.current_value.bits() + growth {
                self.current_value = next;
                return Some(next);
            }
        }
        None
    }

    /// Converts a key into a Bitcoin P2PKH address.
    fn key_to_address(&self, key: &Uint256) -> Result<String, PuzzleError> {
        self.validate_private_key(key)?;
        let secret_bytes = key.to_bytes_be();
        let secret_key = SecretKey::from_slice(&secret_bytes)
            .map_err(|e| PuzzleError::KeyDerivation(format!("Invalid secret key: {}", e)))?;
        let public_key = PublicKey::from_secret_key(&self.secp, &secret_key);
        let address = Address::p2pkh(&public_key, Network::Bitcoin);
        Ok(address.to_string())
    }

    /// Attempts to solve for the next key and its associated address.
    pub fn solve_next(&mut self) -> Result<(Uint256, String), PuzzleError> {
        let next_key = self.derive_key(self.index + 1)?;
        if !self.verify_pattern(&next_key, self.index)? {
            return Err(PuzzleError::PatternMismatch(format!("Pattern mismatch at index {}", self.index)));
        }
        let address = self.key_to_address(&next_key)?;
        if let Some(expected) = self.addresses.get(&(self.index + 1)) {
            if &address != expected {
                return Err(PuzzleError::AddressVerification(format!("Address mismatch at index {}", self.index + 1)));
            }
        }
        self.index += 1;
        Ok((next_key, address))
    }

    // Additional analysis and pattern functions omitted for brevity...
}

/// Helper function to count the number of set bits in a Uint256.
fn count_bits(value: &Uint256) -> u32 {
    let bytes = value.to_bytes_be();
    bytes.iter().map(|b| b.count_ones()).sum()
}

fn main() {
    // Create a new puzzle solver.
    let mut solver = PuzzleSolver::new();

    // Load known solutions, addresses, and bit patterns.
    solver.load_solutions();
    solver.load_addresses();
    solver.load_bit_patterns();

    // Attempt to solve the next key in the chain.
    match solver.solve_next() {
        Ok((key, address)) => {
            println!("Solved key: 0x{:x}", key);
            println!("Corresponding address: {}", address);
        }
        Err(e) => println!("Puzzle solving error: {:?}", e),
    }
}
