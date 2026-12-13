// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Iterator adaptor fix
// Conversation ID: 67ac1ceb-fa74-8004-afbe-635c112f7659
// Created: 2025-02-12T04:00:44.246508+00:00  Concepts: Kangaroo/BSGS/Pollard
// Export path: scripts/1917--iterator-adaptor-fix--67ac1ceb-fa74-8004-afbe-635c112f7659/020.rs  SHA256: b197dae355fb8e60dd77273274918520ce998d1924e5df61a2c16c82222d5f2a
// === macros.rs ===
// These macros implement Serializable for types by serializing one or more fields.

#[macro_export]
macro_rules! impl_serializable {
    ($ty:ty, $($field:ident),+) => {
        impl crate::serialize::Serializable for $ty {
            fn serialize(&self) -> Vec<u8> {
                let mut ret = Vec::new();
                $(
                    ret.extend(self.$field.serialize());
                )+
                ret
            }
        }
    };
}

#[macro_export]
macro_rules! impl_serializable_newtype {
    ($ty:ty, $inner:ty) => {
        impl crate::serialize::Serializable for $ty {
            fn serialize(&self) -> Vec<u8> {
                // Assumes the newtype wraps a single field accessible via .0
                let inner: &$inner = &self.0;
                inner.serialize()
            }
        }
    };
}
