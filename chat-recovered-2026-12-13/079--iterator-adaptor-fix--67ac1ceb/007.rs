// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Iterator adaptor fix
// Conversation ID: 67ac1ceb-fa74-8004-afbe-635c112f7659
// Created: 2025-02-12T04:00:44.246508+00:00  Concepts: Kangaroo/BSGS/Pollard
// Export path: scripts/1917--iterator-adaptor-fix--67ac1ceb-fa74-8004-afbe-635c112f7659/021.rs  SHA256: b5dd27b97690620053c014ea3d39ee84f92391c73c9d4b0c9ec918296d93b49e
// === network/message.rs ===
// Dummy message types that we want to serialize.

use crate::serialize::Sha256dHash;

pub mod message {
    use super::Sha256dHash;

    // A dummy GetHeadersMessage with three fields.
    pub struct GetHeadersMessage {
        pub version: u32,
        pub locator_hashes: Vec<Sha256dHash>,
        pub stop_hash: Sha256dHash,
    }

    // A dummy InventoryMessage newtype wrapping a Vec of Inventory.
    pub struct InventoryMessage(pub Vec<Inventory>);

    // A dummy Inventory type.
    #[derive(Clone)]
    pub struct Inventory(pub u32);
}
