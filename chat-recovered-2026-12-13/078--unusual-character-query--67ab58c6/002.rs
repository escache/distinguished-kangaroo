// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Unusual Character Query
// Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
// Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
// Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/002.rs  SHA256: 1b607d43fd27c429b9c34bb01074c12e3ce5c42bf7437d4f10f8d316e3801f46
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
//! # Blockdata Constants
//!
//! This module provides various constants relating to the blockchain and
//! consensus code. In particular, it defines the genesis block and its
//! single transaction.

use crate::blockdata::opcodes;
use crate::blockdata::script::Script;
use crate::blockdata::transaction::{Transaction, TxOut, TxIn};
use crate::blockdata::block::{Block, BlockHeader};
use crate::util::misc::hex_bytes;
use crate::util::hash::Sha256dHash;
use crate::util::uint256::Uint256;
#[cfg(test)]
use network::serialize::Serializable;

/// Maximum sequence number.
pub const MAX_SEQUENCE: u32 = 0xFFFFFFFF;
/// Number of satoshis in one bitcoin.
pub const COIN_VALUE: u64 = 100_000_000;
/// Number of blocks between difficulty adjustments.
pub const DIFFCHANGE_INTERVAL: u32 = 2016;
/// Expected timespan (in seconds) between difficulty adjustments.
pub const DIFFCHANGE_TIMESPAN: u32 = 14 * 24 * 3600;

/// Returns the maximum target for the proof-of-work, as defined by shifting a 16-bit
/// value (0xFFFF) left by 208 bits. (In Bitcoin, this is described as ~((u256)0 >> 32))
pub fn max_target() -> Uint256 {
    Uint256::from_u64(0xFFFF).unwrap() << 208
}

/// Constructs and returns the coinbase (and only) transaction of the genesis block.
pub fn genesis_tx() -> Transaction {
    let mut tx = Transaction {
        version: 1,
        lock_time: 0,
        input: Vec::new(),
        output: Vec::new(),
    };

    // Build the input script: push two scriptints and a slice with the famous message.
    let mut in_script = Script::new();
    in_script.push_scriptint(486604799);
    in_script.push_scriptint(4);
    in_script.push_slice(b"The Times 03/Jan/2009 Chancellor on brink of second bailout for banks");

    tx.input.push(TxIn {
        prev_hash: Default::default(), // Represents the "zero hash"
        prev_index: 0xFFFFFFFF,
        script_sig: in_script,
        sequence: MAX_SEQUENCE,
    });

    // Build the output script: push the public key and then OP_CHECKSIG.
    let pubkey_bytes = hex_bytes(
        "04678afdb0fe5548271967f1a67130b7105cd6a828e03909a67962e0ea1f61deb649f6bc3f4cef38c4f35504e51ec112de5c384df7ba0b8d578a4c702b6bf11d5f",
    )
    .expect("Invalid hex in genesis pubkey");
    let mut out_script = Script::new();
    out_script.push_slice(pubkey_bytes.as_slice());
    out_script.push_opcode(opcodes::all::OP_CHECKSIG);

    tx.output.push(TxOut {
        value: 50 * COIN_VALUE,
        script_pubkey: out_script,
    });

    tx
}

/// Constructs and returns the genesis block.
pub fn genesis_block() -> Block {
    let txdata = vec![genesis_tx()];
    let header = BlockHeader {
        version: 1,
        prev_blockhash: Default::default(),
        merkle_root: txdata.merkle_root(), // Assumes a helper method `merkle_root()` exists on a slice of transactions.
        time: 1231006505,
        bits: 0x1d00ffff,
        nonce: 2083236893,
    };

    Block { header, txdata }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::util::misc::hex_bytes;
    use network::serialize::Serializable;
    use std::default::Default;

    #[test]
    fn test_genesis_tx() {
        let tx = genesis_tx();

        assert_eq!(tx.version, 1);
        assert_eq!(tx.input.len(), 1);
        // The previous hash should be all zeroes.
        assert_eq!(tx.input[0].prev_hash, Default::default());
        assert_eq!(tx.input[0].prev_index, 0xFFFFFFFF);
        let expected_script_sig = hex_bytes("4d04ffff001d0104455468652054696d65732030332f4a616e2f32303039204368616e63656c6c6f72206f6e206272696e6b206f66207365636f6e64206261696c6f757420666f722062616e6b73")
            .expect("Invalid hex in script_sig");
        assert_eq!(tx.input[0].script_sig.serialize(), expected_script_sig);
        assert_eq!(tx.input[0].sequence, MAX_SEQUENCE);
        assert_eq!(tx.output.len(), 1);
        let expected_script_pubkey = hex_bytes("434104678afdb0fe5548271967f1a67130b7105cd6a828e03909a67962e0ea1f61deb649f6bc3f4cef38c4f35504e51ec112de5c384df7ba0b8d578a4c702b6bf11d5fac")
            .expect("Invalid hex in script_pubkey");
        assert_eq!(tx.output[0].script_pubkey.serialize(), expected_script_pubkey);
        assert_eq!(tx.output[0].value, 50 * COIN_VALUE);
    }

    #[test]
    fn test_genesis_block() {
        let block = genesis_block();

        assert_eq!(block.header.version, 1);
        assert_eq!(block.header.prev_blockhash, Default::default());
        let expected_merkle = hex_bytes("4a5e1e4baab89f3a32518a88c31bc87f618f76673e2cc77ab2127b7afdeda33b")
            .expect("Invalid hex in merkle root");
        // Assuming the merkle root is stored in little-endian order, reverse for display comparison.
        assert_eq!(
            block.header.merkle_root.serialize().iter().rev().copied().collect::<Vec<u8>>(),
            expected_merkle
        );
        assert_eq!(block.header.time, 1231006505);
        assert_eq!(block.header.bits, 0x1d00ffff);
        assert_eq!(block.header.nonce, 2083236893);
        let expected_block_hash = hex_bytes("000000000019d6689c085ae165831e934ff763ae46a2a6c172b3f1b60a8ce26f")
            .expect("Invalid hex in block hash");
        assert_eq!(
            block.header.hash().serialize().iter().rev().copied().collect::<Vec<u8>>(),
            expected_block_hash
        );
    }
}
