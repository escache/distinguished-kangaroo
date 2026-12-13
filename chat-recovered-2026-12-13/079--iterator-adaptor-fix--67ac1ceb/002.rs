// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Iterator adaptor fix
// Conversation ID: 67ac1ceb-fa74-8004-afbe-635c112f7659
// Created: 2025-02-12T04:00:44.246508+00:00  Concepts: Kangaroo/BSGS/Pollard
// Export path: scripts/1917--iterator-adaptor-fix--67ac1ceb-fa74-8004-afbe-635c112f7659/012.rs  SHA256: d590551649e479aea000c9bca0fffdd40f5d4b75e17e58c678c110af363259e7
pub struct NullIterator<T> {
    _marker: PhantomData<T>, // using PhantomData if T is needed for type information
}

impl<T> Iterator for NullIterator<T> {
    type Item = T;

    #[inline]
    fn next(&mut self) -> Option<T> {
        None
    }

    #[inline]
    fn size_hint(&self) -> (usize, Option<usize>) {
        (0, Some(0))
    }
}

impl<T> NullIterator<T> {
    pub fn new() -> Self {
        NullIterator { _marker: PhantomData }
    }
}
