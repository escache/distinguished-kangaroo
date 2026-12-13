// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Iterator adaptor fix
// Conversation ID: 67ac1ceb-fa74-8004-afbe-635c112f7659
// Created: 2025-02-12T04:00:44.246508+00:00  Concepts: Kangaroo/BSGS/Pollard
// Export path: scripts/1917--iterator-adaptor-fix--67ac1ceb-fa74-8004-afbe-635c112f7659/023.rs  SHA256: dc7e28bbb1130e6b187a5a77e0c8ad5977c8aa32f677c7c411ba57a7f5b2c4a1
// === main.rs ===
// This is the crate root that pulls everything together.

#![allow(dead_code)]
#![allow(unused_imports)]

// Crate-level doc attributes belong at the crate root.
#![doc(html_logo_url = "https://www.wpsoftware.net/rustdoc/logo.png", 
       html_favicon_url = "https://www.wpsoftware.net/rustdoc/favicon.ico")]

mod serialize;
mod macros;
mod network {
    pub mod serialize;
    pub mod message;
}

use crate::macros::{impl_serializable, impl_serializable_newtype};
use crate::network::message::{Inventory, InventoryMessage, GetHeadersMessage};
use crate::serialize::Serializable;

// Implement Serializable for Inventory.
impl Serializable for Inventory {
    fn serialize(&self) -> Vec<u8> {
        self.0.to_le_bytes().to_vec()
    }
}

// Use the macros to implement Serializable for GetHeadersMessage and InventoryMessage.
impl_serializable!(GetHeadersMessage, version, locator_hashes, stop_hash);
impl_serializable_newtype!(InventoryMessage, Vec<Inventory>);

fn main() {
    use crate::network::message::GetHeadersMessage;
    use crate::serialize::Sha256dHash;

    // Create a sample GetHeadersMessage.
    let msg = GetHeadersMessage {
        version: 70015,
        locator_hashes: vec![
            Sha256dHash([0; 32]),
            Sha256dHash([1; 32]),
        ],
        stop_hash: Sha256dHash([2; 32]),
    };

    let serialized = msg.serialize();
    println!("Serialized GetHeadersMessage: {:?}", serialized);

    // Create and serialize an InventoryMessage.
    use crate::network::message::{InventoryMessage, Inventory};
    let inv_msg = InventoryMessage(vec![Inventory(42), Inventory(100)]);
    println!("Serialized InventoryMessage: {:?}", inv_msg.serialize());
}
