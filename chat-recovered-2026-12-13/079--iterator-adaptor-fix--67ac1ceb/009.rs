// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Iterator adaptor fix
// Conversation ID: 67ac1ceb-fa74-8004-afbe-635c112f7659
// Created: 2025-02-12T04:00:44.246508+00:00  Concepts: Kangaroo/BSGS/Pollard
// Export path: scripts/1917--iterator-adaptor-fix--67ac1ceb-fa74-8004-afbe-635c112f7659/026.rs  SHA256: 197fe68f4cd9c689832ad46c3b9a5cd2ff99966b062bc3779e2003f6e0f59096
  mod internal {
      use std::marker::PhantomData;
  
      pub struct NullIteratorImpl<T> {
          _marker: PhantomData<T>,
      }
  
      impl<T> NullIteratorImpl<T> {
          pub fn new() -> Self {
              NullIteratorImpl { _marker: PhantomData }
          }
      }
  
      impl<T> Iterator for NullIteratorImpl<T> {
          type Item = T;
  
          fn next(&mut self) -> Option<T> {
              None
          }
  
          fn size_hint(&self) -> (usize, Option<usize>) {
              (0, Some(0))
          }
      }
  }
  
  // Re-export with the same name as before:
  pub use internal::NullIteratorImpl as NullIterator;
  
