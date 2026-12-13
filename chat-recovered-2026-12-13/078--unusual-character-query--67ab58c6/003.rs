// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Unusual Character Query
// Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
// Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
// Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/003.rs  SHA256: 20791d933981228c4e30d92cd2de84d81430bae6e537cb7329f8928c3d0dce2c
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
//! # Bitcoin Transaction
//!
//! A transaction describes a transfer of money. It consumes previously-unspent
//! transaction outputs and produces new ones, satisfying the condition to spend
//! the old outputs (typically a digital signature with a specific key must be
//! provided) and defining the condition to spend the new ones. The use of digital
//! signatures ensures that coins cannot be spent by unauthorized parties.
//!
//! This module provides the structures and functions needed to support transactions.

use std::io::Result;
use util::hash::Sha256dHash;
use network::serialize::{Serializable, SerializeIter};
use crate::blockdata::script::Script;
#[cfg(test)]
use util::misc::hex_bytes;

/// A transaction input defines old coins to be consumed.
pub struct TxIn {
    /// The hash of the transaction whose output is being used as an input.
    pub prev_hash: Sha256dHash,
    /// The index of the output in the previous transaction.
    pub prev_index: u32,
    /// The unlocking script that satisfies the conditions of the referenced output.
    pub script_sig: Script,
    /// The sequence number, which can suggest miner preference among conflicting transactions.
    pub sequence: u32,
}

/// A transaction output defines new coins to be created.
pub struct TxOut {
    /// The value of the output, in satoshis.
    pub value: u64,
    /// The locking script that specifies the conditions to spend this output.
    pub script_pubkey: Script,
}

/// A Bitcoin transaction describes an authenticated movement of coins.
pub struct Transaction {
    /// Protocol version (should always be 1).
    pub version: u32,
    /// Block number before which this transaction is valid, or 0 if valid immediately.
    pub lock_time: u32,
    /// List of transaction inputs.
    pub input: Vec<TxIn>,
    /// List of transaction outputs.
    pub output: Vec<TxOut>,
}

// Macro calls remain unchanged; we assume that impl_serializable! is defined elsewhere.
impl_serializable!(TxIn, prev_hash, prev_index, script_sig, sequence);
impl_serializable!(TxOut, value, script_pubkey);
impl_serializable!(Transaction, version, input, output, lock_time);

#[cfg(test)]
mod tests {
    use super::*;
    use util::misc::hex_bytes;
    use network::serialize::Serializable;
    use std::io::Result;
    use std::default::Default;

    #[test]
    fn test_txin() {
        // Deserialize a transaction input from hex.
        let txin: Result<TxIn> = Serializable::deserialize(
            hex_bytes("a15d57094aa7a21a28cb20b59aab8fc7d1149a3bdbcddba9c622e4f5f6a99ece010000006c493046022100f93bb0e7d8db7bd46e40132d1f8242026e045f03a0efe71bbb8e3f475e970d790221009337cd7f1f929f00cc6ff01f03729b069a7c21b59b1736ddfee5db5946c5da8c0121033b9b137ee87d5a812d6f506efdd37f0affa7ffc310711c06c7f3e097c9447c52ffffffff")
                .into_iter()
        );
        assert!(txin.is_ok());
    }

    #[test]
    fn test_transaction() {
        let hex_tx = hex_bytes("0100000001a15d57094aa7a21a28cb20b59aab8fc7d1149a3bdbcddba9c622e4f5f6a99ece010000006c493046022100f93bb0e7d8db7bd46e40132d1f8242026e045f03a0efe71bbb8e3f475e970d790221009337cd7f1f929f00cc6ff01f03729b069a7c21b59b1736ddfee5db5946c5da8c0121033b9b137ee87d5a812d6f506efdd37f0affa7ffc310711c06c7f3e097c9447c52ffffffff0100e1f505000000001976a9140389035a9225b3839e2bbf32d826a1e222031fd888ac00000000")
            .unwrap();
        let tx: Result<Transaction> =
            Serializable::deserialize(hex_tx.into_iter());
        assert!(tx.is_ok());
        let realtx = tx.unwrap();
        // Check version and number of inputs/outputs.
        assert_eq!(realtx.version, 1);
        assert_eq!(realtx.input.len(), 1);

        // Bitcoin uses little-endian for hash serialization.
        let prev_hash_bytes: Vec<u8> = realtx.input[0]
            .prev_hash
            .as_slice()
            .iter()
            .rev()
            .copied()
            .collect();
        let expected_prev_hash = hex_bytes("ce9ea9f6f5e422c6a9dbcddb3b9a14d1c78fab9ab520cb281aa2a74a09575da1")
            .unwrap();
        assert_eq!(prev_hash_bytes, expected_prev_hash);

        assert_eq!(realtx.input[0].prev_index, 1);
        assert_eq!(realtx.output.len(), 1);
        assert_eq!(realtx.lock_time, 0);

        // Check transaction hash (wtxid) in little-endian order.
        let tx_hash: Vec<u8> = realtx.hash().serialize().iter().rev().copied().collect();
        let expected_tx_hash = hex_bytes("a6eab3c14ab5272a58a5ba91505ba1a4b6d7a3a9fcbd187b6cd99a7b6d548cb7")
            .unwrap();
        assert_eq!(tx_hash, expected_tx_hash);
    }
}
