// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Unusual Character Query
// Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
// Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
// Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/012.rs  SHA256: 0fa1037d3acfbaea808b3f6a610e946b0a1c10111b4c2ba50906324f8e4badab
//! # Miscellaneous functions
//!
//! Various utility functions

use std::io::{Error, ErrorKind, Result};

use util::iter::Pairable;

/// Convert a hexadecimal-encoded string to its corresponding bytes.
pub fn hex_bytes(s: &str) -> Result<Vec<u8>> {
    let mut v = Vec::new();
    let mut pairs = s.chars().pair();
    for (hi_char, lo_char) in pairs.by_ref() {
        let hi = hi_char.to_digit(16)
            .ok_or_else(|| Error::new(ErrorKind::InvalidInput, "Invalid hex digit"))?;
        let lo = lo_char.to_digit(16)
            .ok_or_else(|| Error::new(ErrorKind::InvalidInput, "Invalid hex digit"))?;
        v.push((hi * 16 + lo) as u8);
    }
    if pairs.remainder().is_some() {
        Err(Error::new(ErrorKind::InvalidInput, "hexstring of odd length"))
    } else {
        Ok(v)
    }
}

/// Prepend the given string to an error’s message.
pub fn prepend_err<T>(s: &str, res: Result<T>) -> Result<T> {
    res.map_err(|err| Error::new(err.kind(), format!("{}: {}", s, err)))
}

/// Print an error message with a custom prefix.
pub fn consume_err<T>(s: &str, res: Result<T>) {
    if let Err(e) = res {
        println!("{}: {}", s, e);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    // Assume that util::misc::hex_bytes is available as a helper in tests.
    use util::misc::hex_bytes as hex_helper;

    #[test]
    fn test_hex_bytes() {
        // "abcd" in hex should yield 0xab, 0xcd.
        assert_eq!(hex_bytes("abcd").unwrap(), vec![0xab, 0xcd]);
        // Odd-length strings should result in an error.
        assert!(hex_bytes("abcde").is_err());
        // Mixed-case hex strings are accepted.
        assert!(hex_bytes("aBcDeF").is_ok());
        // Invalid hex characters result in an error.
        assert!(hex_bytes("aBcD4eFL").is_err());
    }
}
