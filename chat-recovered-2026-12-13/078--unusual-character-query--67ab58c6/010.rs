// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Unusual Character Query
// Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
// Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
// Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/010.rs  SHA256: 0bc365e0637b1b875596f463611ffefffba0e592da6b79cb2024d9bfa87689df
// Rust Bitcoin Library
// Written in 2014 by
//   Andrew Poelstra <apoelstra@wpsoftware.net>
//
// To the extent possible under law, the author(s) have dedicated all
// copyright and related and neighboring rights to this software to
// the public domain worldwide. This software is distributed without
// any warranty.
//
// You should have received a copy of the CC0 Public Domain Dedication
// along with this software.
// If not, see <http://creativecommons.org/publicdomain/zero/1.0/>.

#![doc(
    html_logo_url = "https://www.wpsoftware.net/rustdoc/logo.png",
    html_favicon_url = "https://www.wpsoftware.net/rustdoc/favicon.ico"
)]
//! # Hash functions
//!
//! Utility functions related to hashing data, including merkleization.

use collections::bitv::{Bitv, from_bytes};
use core::char::from_digit;
use core::cmp::min;
use std::fmt::{LowerHex, Formatter, Result as FmtResult};
use std::io::{Error, ErrorKind, Result as IoResult};
use std::mem::transmute;

use crypto::digest::Digest;
use crypto::sha2;

use network::serialize::Serializable;
use util::iter::FixedTakeable;
use util::uint256::Uint256;

/// A Bitcoin hash (double-SHA256) stored as 32 bytes.
pub struct Sha256dHash([u8; 32]);

/// Returns the all-zeroes "hash".
pub fn zero_hash() -> Sha256dHash {
    Sha256dHash([0u8; 32])
}

impl Sha256dHash {
    /// Creates a hash by applying SHA256 twice on the input data.
    pub fn from_data(data: &[u8]) -> Sha256dHash {
        let mut ret = {
            let Sha256dHash(z) = zero_hash();
            z
        };
        let mut sha = sha2::Sha256::new();
        sha.input(data);
        sha.result(&mut ret);
        sha.reset();
        sha.input(&ret);
        sha.result(&mut ret);
        Sha256dHash(ret)
    }

    /// Returns a slice containing the bytes of the hash.
    pub fn as_slice(&self) -> &[u8] {
        &self.0
    }

    /// Converts the hash to a Bitv.
    pub fn as_bitv(&self) -> Bitv {
        from_bytes(self.as_slice())
    }

    /// Converts the hash to a Uint256, interpreting the bytes as little-endian.
    pub fn as_uint256(&self) -> Uint256 {
        // SAFETY: transmuting a [u8; 32] to a Uint256 is valid if Uint256 is a wrapper around [u8; 32].
        unsafe { Uint256(transmute(self.0)) }
    }
}

impl Clone for Sha256dHash {
    fn clone(&self) -> Sha256dHash {
        *self
    }
}

impl PartialEq for Sha256dHash {
    fn eq(&self, other: &Sha256dHash) -> bool {
        // Using iterator-based equality checking.
        self.0.iter().zip(other.0.iter()).all(|(a, b)| a == b)
    }
}

impl Serializable for Sha256dHash {
    fn serialize(&self) -> Vec<u8> {
        self.0.to_vec()
    }

    fn deserialize<I: Iterator<Item = u8>>(iter: I) -> IoResult<Sha256dHash> {
        let mut ret = [0u8; 32];
        let mut fixediter = iter.enumerate().fixed_take(32);
        for (i, byte) in fixediter.by_ref() {
            ret[i] = byte;
        }
        if fixediter.is_err() {
            Err(Error::new(
                ErrorKind::InvalidInput,
                format!(
                    "unexpected end of input: need 32 bytes, was {} short.",
                    fixediter.remaining()
                ),
            ))
        } else {
            Ok(Sha256dHash(ret))
        }
    }
}

impl LowerHex for Sha256dHash {
    fn fmt(&self, f: &mut Formatter) -> FmtResult {
        let mut buf = [0u8; 64];
        // Bitcoin displays hashes in little-endian order.
        for (i, &byte) in self.0.iter().rev().enumerate() {
            buf[2 * i] = from_digit((byte / 16) as u32, 16).unwrap() as u8;
            buf[2 * i + 1] = from_digit((byte % 16) as u32, 16).unwrap() as u8;
        }
        f.write(&buf)
    }
}

/// Constructs a merkle tree from a slice of Serializable objects,
/// and returns the merkle root (as a Sha256dHash).
pub fn merkle_root<T: Serializable>(data: &[T]) -> Sha256dHash {
    // Helper recursive function that takes a vector of Sha256dHash.
    fn merkle_root_recursive(mut hashes: Vec<Sha256dHash>) -> Sha256dHash {
        if hashes.is_empty() {
            return zero_hash();
        }
        if hashes.len() == 1 {
            return hashes[0].clone();
        }
        let mut next_level = Vec::new();
        for idx in (0..hashes.len()).step_by(2) {
            let hash1 = &hashes[idx];
            let hash2 = if idx + 1 < hashes.len() {
                &hashes[idx + 1]
            } else {
                // If odd number of elements, duplicate the last one.
                &hashes[idx]
            };
            let mut combined = hash1.serialize();
            combined.extend(hash2.serialize());
            next_level.push(Sha256dHash::from_data(&combined));
        }
        merkle_root_recursive(next_level)
    }
    let initial_hashes: Vec<Sha256dHash> = data.iter().map(|obj| obj.hash()).collect();
    merkle_root_recursive(initial_hashes)
}

#[cfg(test)]
mod tests {
    use collections::bitv::from_bytes;
    use util::hash::Sha256dHash;
    use util::misc::hex_bytes;

    #[test]
    fn test_sha256d() {
        assert_eq!(
            Sha256dHash::from_data(&[]).as_slice(),
            hex_bytes("5df6e0e2761359d30a8275058e299fcc0381534545f55cf43e41983f5d4c9456")
                .unwrap()
                .as_slice()
        );
        assert_eq!(
            Sha256dHash::from_data(b"TEST").as_slice(),
            hex_bytes("d7bd34bfe44a18d2aa755a344fe3e6b06ed0473772e6dfce16ac71ba0b0a241c")
                .unwrap()
                .as_slice()
        );
    }

    #[test]
    fn test_hash_to_bitv() {
        assert_eq!(
            Sha256dHash::from_data(&[]).as_bitv(),
            from_bytes(
                hex_bytes("5df6e0e2761359d30a8275058e299fcc0381534545f55cf43e41983f5d4c9456")
                    .unwrap()
                    .as_slice()
            )
        );
    }
}
