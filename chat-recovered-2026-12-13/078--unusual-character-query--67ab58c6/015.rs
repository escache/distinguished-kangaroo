// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Unusual Character Query
// Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
// Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
// Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/015.rs  SHA256: 049f6099c02982a619f5b9b5f44b1f7e25c5b0f821a81a716ad11ec0d44eec5a
//! # Rust Bitcoin Library
//!
//! This is a library that supports the Bitcoin network protocol and associated
//! primitives. It is designed for Rust programs built to work with the Bitcoin
//! network.
//!
//! The library is written entirely in Rust to illustrate the benefits of strong type
//! safety (including ownership and lifetimes) for financial and cryptographic software.

#![deny(non_camel_case_types)]
#![warn(missing_docs)]
#![feature(box_syntax)]  // if needed; otherwise, consider removing if not on nightly

// Expose macros first.
#[macro_use]
mod macros;

// Then modules.
pub mod blockdata;
pub mod network;
pub mod util;

// Re-export macros for public use.
pub use macros::{impl_serializable, impl_serializable_newtype, impl_message};

// Re-export internal modules for intra-crate use.
pub(crate) use blockdata::*;
pub(crate) use network::*;
pub(crate) use util::*;

// Re-export macros for external use.
// (The macro body is omitted; in the actual library it would be fully defined.)
#[macro_export]
macro_rules! impl_serializable {
    ($name:ident, $($field:ident),+) => {
        // ... macro implementation here ...
    };
}
