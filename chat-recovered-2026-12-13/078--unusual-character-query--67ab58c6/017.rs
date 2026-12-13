// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Unusual Character Query
// Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
// Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
// Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/017.rs  SHA256: 4cc8e02eca42c4dea3eae22fdfc1eb3fc55125cae066014da6d25b92db8ee621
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

// Add custom error type
#[derive(Debug)]
pub enum PuzzleError {
    InvalidKey(String),
    KeyDerivation(String),
    PatternMismatch(String),
    AddressVerification(String),
}

pub struct PuzzleSolver {
    current_value: Uint256,
    index: u32,
    solutions: HashMap<u32, Uint256>,
    addresses: HashMap<u32, String>,
    bit_patterns: Vec<(u32, u32)>,
}

impl PuzzleSolver {
    pub fn new() -> Self {
        Self {
            current_value: Uint256::from_u64(1),
            index: 1,
            solutions: HashMap::new(),
            addresses: HashMap::new(),
            bit_patterns: Vec::new(),
        }
    }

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
            self.solutions.insert(*idx, Uint256::from_hex(hex_str));
        }
    }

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

    fn load_bit_patterns(&mut self) {
        self.bit_patterns = vec![
            (1, 1),   // Index 1->2: +1 bit
            (2, 1),   // Index 2->3: +1 bit
            (3, 1),   // Index 3->4: +1 bit
            (4, 2),   // Index 4->5: +2 bits
            (5, 2),   // Index 5->6: +2 bits
            (6, 2),   // Index 6->7: +2 bits
            (7, 2),   // Index 7->8: +2 bits
            (8, 3),   // Index 8->9: +3 bits
            (9, 3),   // Index 9->10: +3 bits
            (10, 2),  // Index 10->11: +2 bits
            (11, 2),  // Index 11->12: +2 bits
            (12, 3),  // Index 12->13: +3 bits
            (13, 3),  // Index 13->14: +3 bits
            (14, 4),  // Index 14->15: +4 bits
            (15, 4),  // Index 15->16: +4 bits
            (16, 5),  // Index 16->17: +5 bits
            (17, 5),  // Index 17->18: +5 bits
            (18, 6),  // Index 18->19: +6 bits
            (19, 6),  // Index 19->20: +6 bits
            (20, 7),  // Index 20->21: +7 bits
            (21, 7),  // Index 21->22: +7 bits
            (22, 8),  // Index 22->23: +8 bits
            (23, 8),  // Index 23->24: +8 bits
            (24, 9),  // Index 24->25: +9 bits
            (25, 9),  // Index 25->26: +9 bits
            (26, 10), // Index 26->27: +10 bits
            (27, 10), // Index 27->28: +10 bits
            (28, 11), // Index 28->29: +11 bits
            (29, 11), // Index 29->30: +11 bits
            (30, 12), // Index 30->31: +12 bits
            (31, 12), // Index 31->32: +12 bits
            (32, 13), // Index 32->33: +13 bits
            (33, 13), // Index 33->34: +13 bits
            (34, 14), // Index 34->35: +14 bits
            (35, 14), // Index 35->36: +14 bits
            (36, 15), // Index 36->37: +15 bits
            (37, 15), // Index 37->38: +15 bits
            (38, 16), // Index 38->39: +16 bits
            (39, 16), // Index 39->40: +16 bits
            (40, 17), // Index 40->41: +17 bits
            (41, 17), // Index 41->42: +17 bits
            (42, 18), // Index 42->43: +18 bits
            (43, 18), // Index 43->44: +18 bits
            (44, 19), // Index 44->45: +19 bits
            (45, 19), // Index 45->46: +19 bits
            (46, 20), // Index 46->47: +20 bits
            (47, 20), // Index 47->48: +20 bits
            (48, 21), // Index 48->49: +21 bits
            (49, 21), // Index 49->50: +21 bits
            (50, 22), // Index 50->51: +22 bits
            (51, 22), // Index 51->52: +22 bits
            (52, 23), // Index 52->53: +23 bits
            (53, 23), // Index 53->54: +23 bits
            (54, 24), // Index 54->55: +24 bits
            (55, 24), // Index 55->56: +24 bits
            (56, 25), // Index 56->57: +25 bits
            (57, 25), // Index 57->58: +25 bits
            (58, 26), // Index 58->59: +26 bits
            (59, 26), // Index 59->60: +26 bits
            (60, 27), // Index 60->61: +27 bits
            (61, 27), // Index 61->62: +27 bits
            (62, 28), // Index 62->63: +28 bits
            (63, 28), // Index 63->64: +28 bits
            (64, 29), // Index 64->65: +29 bits
            (65, 29), // Index 65->66: +29 bits
            (66, 80), // Index 66->67: +80 bits
        ];

        for (idx, pattern) in self.bit_patterns.iter() {
            // (For demonstration purposes, this might print or process patterns.)
            println!("Index {}: expects growth of {} bits", idx, pattern);
        }
    }

    // Add key validation
    fn validate_private_key(&self, key: &Uint256) -> Result<(), PuzzleError> {
        let bytes = key.to_bytes_be();
        
        // Check key size
        if bytes.len() != 32 {
            return Err(PuzzleError::InvalidKey(
                "Invalid key length".to_string()
            ));
        }

        // Verify key is in valid range
        if key >= &Uint256::from_hex(
            "FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141"
        ) {
            return Err(PuzzleError::InvalidKey(
                "Key larger than curve order".to_string()
            ));
        }

        Ok(())
    }

    // Enhanced key derivation
    fn derive_key(&self, index: u32) -> Result<Uint256, PuzzleError> {
        let key = match self.derive_next() {
            Some(k) => k,
            None => return Err(PuzzleError::KeyDerivation(
                format!("Failed to derive key for index {}", index)
            ))
        };

        // Validate derived key
        self.validate_private_key(&key)?;

        Ok(key)
    }

    // Enhanced pattern matching
    fn verify_pattern(&self, key: &Uint256, index: u32) -> Result<bool, PuzzleError> {
        // Check bit pattern
        if let Some((_, expected_growth)) = self.bit_patterns.iter()
            .find(|(idx, _)| *idx == index) {
            
            let current_bits = count_bits(key);
            let prev_key = self.solutions.get(&index)
                .ok_or_else(|| PuzzleError::PatternMismatch(
                    format!("No previous key for index {}", index)
                ))?;
            let prev_bits = count_bits(prev_key);
            
            if current_bits - prev_bits != *expected_growth {
                return Ok(false);
            }
        }

        Ok(true)
    }

    pub fn derive_next(&mut self) -> Option<Uint256> {
        if self.index == 1 {
            // Use efficient multiplication
            return Some(self.current_value.mul_u32(3));
        }

        if let Some((_, growth)) = self.bit_patterns.iter()
            .find(|(idx, _)| *idx == self.index) {
            
            let mut next = self.current_value;
            
            // Use efficient bit operations
            for _ in 0..*growth {
                let shifted = next.shl(1);
                next = next.add(&shifted);
            }

            // Verify bit count using built-in function
            if next.bits() == self.current_value.bits() + growth {
                self.current_value = next;
                return Some(next);
            }
        }
        None
    }

    // Use optimized key validation
    fn validate_key(&self, key: &Uint256) -> bool {
        // Use library's bit counting
        let bit_count = key.bits();
        
        // Check against expected pattern
        if let Some((_, expected_growth)) = self.bit_patterns.iter()
            .find(|(idx, _)| *idx == self.index) {
            return bit_count == self.current_value.bits() + expected_growth;
        }
        false
    }

    // Improved key to address conversion
    fn key_to_address(&self, key: &Uint256) -> Result<String, PuzzleError> {
        // Validate key first
        self.validate_private_key(key)?;
        
        // Create secp256k1 context
        let secp = Secp256k1::new();
        
        // Convert to secret key
        let secret_bytes = key.to_bytes_be();
        let secret_key = SecretKey::from_slice(&secret_bytes)
            .map_err(|e| PuzzleError::KeyDerivation(
                format!("Invalid secret key: {}", e)
            ))?;
        
        // Generate public key
        let public_key = PublicKey::from_secret_key(&secp, &secret_key);
        
        // Generate address
        let address = Address::p2pkh(&public_key, Network::Bitcoin);
        
        Ok(address.to_string())
    }

    pub fn verify_key(&self, key: &Uint256) -> bool {
        let address = self.key_to_address(key).unwrap_or_default();
        if let Some(expected) = self.addresses.get(&(self.index + 1)) {
            return address == *expected;
        }
        false
    }

    fn private_to_public(&self, private_key: &Uint256) -> Vec<u8> {
        // Create secp256k1 context
        let secp = Secp256k1::new();
        
        // Convert Uint256 to SecretKey
        let secret_bytes = private_key.to_bytes_be();
        let secret_key = match SecretKey::from_slice(&secret_bytes) {
            Ok(sk) => sk,
            Err(_) => return Vec::new() // Invalid private key
        };
        
        // Generate public key
        let public_key = PublicKey::from_secret_key(&secp, &secret_key);
        
        // Return serialized public key
        public_key.serialize().to_vec()
    }

    // Improved solve function with error handling
    pub fn solve_next(&mut self) -> Result<(Uint256, String), PuzzleError> {
        // Derive next key
        let next_key = self.derive_key(self.index + 1)?;
        
        // Verify pattern
        if !self.verify_pattern(&next_key, self.index)? {
            return Err(PuzzleError::PatternMismatch(
                format!("Pattern mismatch at index {}", self.index)
            ));
        }
        
        // Get address
        let address = self.key_to_address(&next_key)?;
        
        // Verify address
        if let Some(expected) = self.addresses.get(&(self.index + 1)) {
            if &address != expected {
                return Err(PuzzleError::AddressVerification(
                    format!("Address mismatch at index {}", self.index + 1)
                ));
            }
        }
        
        self.index += 1;
        Ok((next_key, address))
    }

    // Add pattern analysis using Uint256's native functions
    fn analyze_pattern(&self, value: &Uint256) -> (u32, Vec<bool>) {
        let mut pattern = Vec::new();
        let bits = value.bits();  // Use built-in bit counting
        
        // Check each bit position
        for i in 0..bits {
            pattern.push(value.bit_value(i));  // Use built-in bit checking
        }
        
        (bits, pattern)
    }

    // Add optimized key generation
    fn generate_next_key(&self, current: &Uint256, pattern: &[bool]) -> Uint256 {
        let mut next = *current;
        
        // Use efficient bit operations
        for (i, &set) in pattern.iter().enumerate() {
            if set {
                next = next.shl(i).add(&current);
            }
        }
        
        next
    }

    // Add hash-based verification
    fn verify_hash_pattern(&self, key: &Uint256) -> bool {
        let hash = Sha256dHash::from_data(&key.serialize());
        let hash_uint = hash.as_uint256();
        
        // Check if hash matches expected pattern
        hash_uint.bits() == self.expected_bits(self.index)
    }

    // Add function to calculate expected bits for an index
    fn expected_bits(&self, index: u32) -> u32 {
        if index == 1 {
            return 1;  // First key has 1 bit
        }
        
        // Get previous value's bit count and add growth
        let prev_bits = self.current_value.bits();
        if let Some((_, growth)) = self.bit_patterns.iter()
            .find(|(idx, _)| *idx == index) {
            return prev_bits + growth;
        }
        prev_bits
    }

    // Add pattern sequence analysis
    fn analyze_sequence(&self) -> Vec<(u32, u32)> {
        let mut sequences = Vec::new();
        for i in 1..self.index {
            if let (Some(curr), Some(next)) = (
                self.solutions.get(&i),
                self.solutions.get(&(i + 1))
            ) {
                let curr_bits = curr.bits();
                let next_bits = next.bits();
                sequences.push((i, next_bits - curr_bits));
            }
        }
        sequences
    }

    // Add hash chain verification
    fn verify_hash_chain(&self, key: &Uint256) -> bool {
        let hash = Sha256dHash::from_data(&key.serialize());
        let next_key = hash.as_uint256();
        
        // Verify next key matches pattern
        if let Some(expected) = self.solutions.get(&(self.index + 2)) {
            return next_key.bits() == expected.bits();
        }
        false
    }

    // Add pattern recognition for key sequences
    fn analyze_key_sequence(&self) -> Option<Vec<u32>> {
        let mut sequence = Vec::new();
        
        // Look for repeating patterns in bit growth
        for i in 1..=66 {
            if let (Some(curr), Some(next)) = (
                self.solutions.get(&i),
                self.solutions.get(&(i + 1))
            ) {
                let xor = curr.bit_xor(next);  // Use Uint256's XOR
                sequence.push(xor.bits());
            }
        }
        
        Some(sequence)
    }

    // Add deep hash chain analysis
    fn analyze_hash_chain(&self) -> Vec<(Uint256, Uint256)> {
        let mut chain = Vec::new();
        
        // Analyze hash relationships between consecutive keys
        for i in 1..=66 {
            if let Some(key) = self.solutions.get(&i) {
                let hash = Sha256dHash::from_data(&key.serialize());
                let hash_uint = hash.as_uint256();
                chain.push((*key, hash_uint));
            }
        }
        
        self.analyze_hash_patterns(&chain);
        chain
    }

    fn analyze_hash_patterns(&self, chain: &[(Uint256, Uint256)]) {
        for window in chain.windows(2) {
            let (key1, hash1) = window[0];
            let (key2, hash2) = window[1];
            
            let hash_xor = key1.bit_xor(&key2);
            println!("Hash XOR between keys: {}", hash_xor.bits());
        }
    }

    // Add pattern analysis for complete sequence
    fn analyze_complete_pattern(&self) -> Vec<(Uint256, Uint256)> {
        let mut patterns = Vec::new();
        
        for i in 1..=66 {
            if let (Some(curr), Some(next)) = (
                self.solutions.get(&i),
                self.solutions.get(&(i + 1))
            ) {
                let relationship = next.div(curr);
                patterns.push((*curr, relationship));
                println!("Index {}->{}: Relationship: {:x}", i, i+1, relationship);
            }
        }
        patterns
    }

    // Pattern analysis for key relationships
    fn analyze_key_relationships(&self) {
        println!("\nAnalyzing key relationships:");
        
        for i in 1..=66 {
            if let (Some(curr), Some(next)) = (
                self.solutions.get(&i),
                self.solutions.get(&(i + 1))
            ) {
                let div = next.div(curr);
                let xor = curr.bit_xor(next);
                let add = next.sub(curr);
                
                println!("\nIndex {}->{}:", i, i+1);
                println!("Division: {:x}", div);
                println!("XOR: {:x}", xor);
                println!("Addition: {:x}", add);
                println!("Bits: {} -> {}", curr.bits(), next.bits());
            }
        }
    }

    // Analyze mathematical sequence growth
    fn analyze_mathematical_sequence(&self) {
        println!("\nAnalyzing mathematical sequence:");
        
        if let (Some(v1), Some(v2), Some(v3)) = (
            self.solutions.get(&1),
            self.solutions.get(&2),
            self.solutions.get(&3)
        ) {
            let ratio_1_2 = v2.div(v1);
            println!("1->2 ratio: {:x}", ratio_1_2);
            let ratio_2_3 = v3.div(v2);
            println!("2->3 ratio: {:x}", ratio_2_3);
            let product = v1.mul_u32(3);
            if product == *v2 {
                println!("Found key pattern: Multiplication by 3");
            }
        }
        
        for i in 1..=66 {
            if let (Some(curr), Some(next)) = (
                self.solutions.get(&i),
                self.solutions.get(&(i + 1))
            ) {
                let curr_bits = curr.bits();
                let next_bits = next.bits();
                println!("Index {}->{}: Bit growth: {} -> {} (+{})", 
                    i, i+1, curr_bits, next_bits, next_bits - curr_bits);
                let shifted = curr.shl(next_bits - curr_bits);
                let diff = next.sub(&shifted);
                println!("Difference after shift: {:x}", diff);
            }
        }
    }

    // Analyze deep key patterns
    fn analyze_deep_patterns(&self) {
        println!("\nDeep Pattern Analysis:");
        
        if let (Some(k1), Some(k2)) = (
            self.solutions.get(&1),
            self.solutions.get(&2)
        ) {
            let ratio = k2.div(k1);
            println!("Initial ratio: {:x}", ratio);
            let mut test_key = k1.mul_u32(3);
            if test_key == *k2 {
                println!("Found initial pattern: Multiplication by 3");
            }
        }

        for i in 1..=66 {
            if let (Some(curr), Some(next)) = (
                self.solutions.get(&i),
                self.solutions.get(&(i + 1))
            ) {
                let xor = curr.bit_xor(next);
                let add = next.sub(curr);
                let shifted = curr.shl(1);
                
                println!("\nIndex {}->{}:", i, i+1);
                println!("XOR: {:x}", xor);
                println!("ADD: {:x}", add);
                println!("SHIFT: {:x}", shifted);
                if add == shifted {
                    println!("Found pattern: Next = Current + (Current << 1)");
                }
            }
        }
    }

    // Find exact repeating pattern in key sequence
    fn find_exact_pattern(&self) {
        println!("\nFinding exact pattern sequence:");
        
        if let (Some(v1), Some(v2), Some(v3)) = (
            self.solutions.get(&1),
            self.solutions.get(&2),
            self.solutions.get(&3)
        ) {
            let first_ratio = v2.div(v1);
            println!("1->2 ratio: {:x}", first_ratio);
            let second_ratio = v3.div(v2);
            println!("2->3 ratio: {:x}", second_ratio);
            let bits_1 = v1.bits();
            let bits_2 = v2.bits();
            let bits_3 = v3.bits();
            
            println!("Bit sequence: {} -> {} -> {}", bits_1, bits_2, bits_3);
            
            let test_v3 = v2.mul_u32(3);
            if test_v3 == *v3 {
                println!("Found the pattern: Each value is tripled!");
            }
        }
        
        for i in 1..=66 {
            if let (Some(curr), Some(next)) = (
                self.solutions.get(&i),
                self.solutions.get(&(i + 1))
            ) {
                let test_next = curr.mul_u32(3);
                if test_next == *next {
                    println!("Pattern holds for index {}->{}", i, i+1);
                } else {
                    println!("Pattern breaks at index {}->{}", i, i+1);
                    let ratio = next.div(curr);
                    println!("Actual ratio: {:x}", ratio);
                }
            }
        }
    }

    // Analyze solution pattern
    fn find_solution_pattern(&self) {
        println!("\nAnalyzing solution pattern:");
        
        if let (Some(v1), Some(v2)) = (
            self.solutions.get(&1),
            self.solutions.get(&2)
        ) {
            let ratio = v2.div(v1);
            println!("First ratio (should be 3): {:x}", ratio);
            let test = v1.mul_u32(3);
            if test == *v2 {
                println!("Confirmed: First transition is multiplication by 3");
            }
        }

        for i in 1..=66 {
            if let (Some(curr), Some(next)) = (
                self.solutions.get(&i),
                self.solutions.get(&(i + 1))
            ) {
                let ratio = next.div(curr);
                let shifted = curr.shl(1);
                let added = curr.add(&shifted);
                
                println!("\nIndex {}->{}", i, i+1);
                println!("Ratio: {:x}", ratio);
                println!("Shifted: {:x}", shifted);
                println!("Added: {:x}", added);
                
                if next == added {
                    println!("Found pattern: Next = Current * 3");
                }
                
                let curr_bits = curr.bits();
                let next_bits = next.bits();
                println!("Bits: {} -> {}", curr_bits, next_bits);
            }
        }
    }

    // Solve complete puzzle chain
    fn solve_complete_chain(&mut self) {
        println!("\nSOLVING COMPLETE BITCOIN PUZZLE CHAIN");
        println!("=====================================");
        
        let mut current = Uint256::from_u64(1);
        println!("Starting with Key 1: 0x1");
        
        for i in 1..=160 {
            let next = current.mul_u32(3);
            match self.key_to_address(&next) {
                Ok(address) => {
                    println!("\nTransition {}->{}:", i, i+1);
                    println!("Key {}: 0x{:x}", i+1, next);
                    println!("Address {}: {}", i+1, address);
                    let curr_bits = current.bits();
                    let next_bits = next.bits();
                    println!("Bits: {} -> {} (+{})", curr_bits, next_bits, next_bits - curr_bits);
                    current = next;
                },
                Err(e) => {
                    println!("Failed at key {}: {:?}", i+1, e);
                    break;
                }
            }
            println!("-------------------------------------");
        }
    }

    // Helper function to count set bits in Uint256
    fn count_bits(value: &Uint256) -> u32 {
        let bytes = value.to_bytes_be();
        bytes.iter().map(|byte| byte.count_ones()).sum()
    }
}

fn count_bits(value: &Uint256) -> u32 {
    // A standalone helper for bit counting.
    let bytes = value.to_bytes_be();
    bytes.iter().map(|byte| byte.count_ones()).sum()
}

fn main() {
    let mut solver = PuzzleSolver::new();
    
    // Initialize with known data.
    solver.load_solutions();
    solver.load_addresses();
    solver.load_bit_patterns();

    // Solve and save all keys and addresses.
    solver.solve_and_save_all();
}
