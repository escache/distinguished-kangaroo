// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Unusual Character Query
// Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
// Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
// Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/004.rs  SHA256: 4f20f09746099fbfad6b8695839ac6967c6f44cb76f08ec624c600a20774743b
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
//! # Bitcoin network addresses
//!
//! This module defines the structures and functions needed to encode
//! network addresses in Bitcoin messages.

use std::io::{Error, ErrorKind, Result};

use crate::network::serialize::Serializable;

/// A message which can be sent on the Bitcoin network.
pub struct Address {
    /// Services provided by the peer whose address this is.
    pub services: u64,
    /// Network byte-order IPv6 address, or an IPv4-mapped IPv6 address.
    pub address: [u8; 16],
    /// Network port.
    pub port: u16,
}

impl Serializable for Address {
    fn serialize(&self) -> Vec<u8> {
        let mut rv = Vec::new();
        // Serialize 'services' via its Serializable implementation.
        rv.extend(self.services.serialize().into_iter());
        // Copy the 16-byte address.
        rv.extend_from_slice(&self.address);
        // Append the port in big-endian form.
        rv.extend(self.port.to_be_bytes().iter().copied());
        rv
    }

    fn deserialize<I: Iterator<u8>>(mut iter: I) -> Result<Address> {
        let services = Serializable::deserialize(iter.by_ref())?;
        let address: [u8; 16] = Serializable::deserialize(iter.by_ref())?;
        // Read two bytes for the port (big-endian)
        let b1 = iter.next().ok_or_else(|| {
            Error::new(ErrorKind::InvalidInput, "Invalid port format: missing first byte")
        })?;
        let b2 = iter.next().ok_or_else(|| {
            Error::new(ErrorKind::InvalidInput, "Invalid port format: missing second byte")
        })?;
        let port = u16::from_be_bytes([b1, b2]);
        Ok(Address {
            services,
            address,
            port,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::network::serialize::Serializable;
    use util::misc::hex_bytes;

    #[test]
    fn serialize_address_test() {
        let addr = Address {
            services: 1,
            address: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xff, 0x0a, 0, 0, 1],
            port: 8333,
        };
        let serialized = addr.serialize();
        let expected: Vec<u8> = vec![
            // services (assuming its Serializable output; here we assume it yields [1, 0, 0, 0, 0, 0, 0, 0])
            1, 0, 0, 0, 0, 0, 0, 0,
            // address (16 bytes)
            0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xff, 0x0a, 0, 0, 1,
            // port in big-endian: 8333 = 0x208d
            0x20, 0x8d,
        ];
        assert_eq!(serialized, expected);
    }

    #[test]
    fn deserialize_address_test() {
        let data: Vec<u8> = vec![
            // services (8 bytes)
            1, 0, 0, 0, 0, 0, 0, 0,
            // address (16 bytes)
            0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xff, 0x0a, 0, 0, 1,
            // port: 0x20, 0x8d (8333)
            0x20, 0x8d,
        ];
        let addr_result: Result<Address> = Serializable::deserialize(data.into_iter());
        assert!(addr_result.is_ok());
        let addr = addr_result.unwrap();
        assert_eq!(addr.services, 1);
        assert_eq!(
            addr.address,
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xff, 0x0a, 0, 0, 1]
        );
        assert_eq!(addr.port, 8333);

        // Test error condition: missing port bytes.
        let incomplete: Vec<u8> = vec![
            1, 0, 0, 0, 0, 0, 0, 0, // services
            0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xff, 0x0a, 0, 0, 1,
            // Missing port bytes
        ];
        let addr_err: Result<Address> = Serializable::deserialize(incomplete.into_iter());
        assert!(addr_err.is_err());
    }
}
