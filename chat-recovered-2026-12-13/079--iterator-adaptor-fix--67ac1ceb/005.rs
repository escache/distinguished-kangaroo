// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Iterator adaptor fix
// Conversation ID: 67ac1ceb-fa74-8004-afbe-635c112f7659
// Created: 2025-02-12T04:00:44.246508+00:00  Concepts: Kangaroo/BSGS/Pollard
// Export path: scripts/1917--iterator-adaptor-fix--67ac1ceb-fa74-8004-afbe-635c112f7659/019.rs  SHA256: e98e0fdc93213f6d706dda622d5553dd2e0cc9422ac9be1ece32e714a66acdb8
// === serialize.rs ===
// This module defines the Serializable trait and implementations for various types.

pub trait Serializable {
    fn serialize(&self) -> Vec<u8>;
}

// Implement Serializable for primitive types.
impl Serializable for u32 {
    fn serialize(&self) -> Vec<u8> {
        self.to_le_bytes().to_vec()
    }
}

impl Serializable for u64 {
    fn serialize(&self) -> Vec<u8> {
        self.to_le_bytes().to_vec()
    }
}

impl Serializable for bool {
    fn serialize(&self) -> Vec<u8> {
        vec![if *self { 1 } else { 0 }]
    }
}

// Implement Serializable for Vec<T> where T: Serializable.
impl<T: Serializable> Serializable for Vec<T> {
    fn serialize(&self) -> Vec<u8> {
        let mut out = Vec::new();
        for item in self {
            out.extend(item.serialize());
        }
        out
    }
}

// Implement Serializable for Option<T> where T: Serializable.
impl<T: Serializable> Serializable for Option<T> {
    fn serialize(&self) -> Vec<u8> {
        match self {
            Some(x) => x.serialize(),
            None => vec![],
        }
    }
}

// Dummy type for Sha256dHash.
#[derive(Clone, Copy)]
pub struct Sha256dHash(pub [u8; 32]);

impl Serializable for Sha256dHash {
    fn serialize(&self) -> Vec<u8> {
        self.0.to_vec()
    }
}
