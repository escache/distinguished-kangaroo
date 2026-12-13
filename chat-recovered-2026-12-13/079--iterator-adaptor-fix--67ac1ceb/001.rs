// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Iterator adaptor fix
// Conversation ID: 67ac1ceb-fa74-8004-afbe-635c112f7659
// Created: 2025-02-12T04:00:44.246508+00:00  Concepts: Kangaroo/BSGS/Pollard
// Export path: scripts/1917--iterator-adaptor-fix--67ac1ceb-fa74-8004-afbe-635c112f7659/001.rs  SHA256: 1f8166b9e74fd8ddfb78d819607e6111ee4b649fbe2cc2b823bc55f2873cf241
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

/// # Iterator Adaptors
///
/// Iterator adaptors needed by Bitcoin but not provided by the Rust
/// standard library.

/// An iterator that always returns `None`.
pub struct NullIterator<T>;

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
    /// Creates a new `NullIterator`.
    pub fn new() -> NullIterator<T> {
        NullIterator
    }
}

/// An iterator adaptor which yields exactly `n_elems` items from an underlying iterator,
/// and sets an error flag if the underlying iterator is exhausted before that.
pub struct FixedTake<I> {
    iter: I,
    n_elems: usize,
    is_err: bool,
}

impl<I: Iterator> Iterator for FixedTake<I> {
    type Item = I::Item;
    
    fn next(&mut self) -> Option<Self::Item> {
        if self.n_elems == 0 {
            None
        } else {
            self.n_elems -= 1;
            match self.iter.next() {
                Some(e) => Some(e),
                None => {
                    self.is_err = true;
                    None
                }
            }
        }
    }
    
    fn size_hint(&self) -> (usize, Option<usize>) {
        // The underlying iterator might yield fewer items, but this adaptor can yield at most `n_elems` more.
        (0, Some(self.n_elems))
    }
}

impl<I> FixedTake<I> {
    /// Constructs a new FixedTake iterator wrapping `iter`, expecting `n_elems` items.
    pub fn new(iter: I, n_elems: usize) -> FixedTake<I> {
        FixedTake {
            iter,
            n_elems,
            is_err: false,
        }
    }
    
    /// Indicates whether the underlying iterator ended before yielding `n_elems` items.
    pub fn is_err(&self) -> bool {
        self.is_err
    }
    
    /// Returns the number of remaining elements expected.
    pub fn remaining(&self) -> usize {
        self.n_elems
    }
}

/// A trait to provide a fixed-take adaptor which yields exactly `n_elems` items.
/// If the underlying iterator yields fewer items than requested, the adaptor enters an error state.
pub trait FixedTakeable: Iterator {
    fn fixed_take(self, n_elems: usize) -> FixedTake<Self>
    where
        Self: Sized,
    {
        FixedTake::new(self, n_elems)
    }
}

impl<I: Iterator> FixedTakeable for I {}

/// An iterator adaptor that yields pairs of consecutive elements.
pub struct Pair<I: Iterator> {
    iter: I,
    last_elem: Option<I::Item>,
}

impl<I: Iterator> Iterator for Pair<I> {
    type Item = (I::Item, I::Item);
    
    #[inline]
    fn next(&mut self) -> Option<Self::Item> {
        if let Some(first) = self.iter.next() {
            if let Some(second) = self.iter.next() {
                Some((first, second))
            } else {
                self.last_elem = Some(first);
                None
            }
        } else {
            None
        }
    }
    
    #[inline]
    fn size_hint(&self) -> (usize, Option<usize>) {
        let (lb, ub) = self.iter.size_hint();
        (lb / 2, ub.map(|u| u / 2))
    }
}

impl<I: Iterator> Pair<I> {
    /// Returns the leftover element if the underlying iterator had an odd number of items.
    #[inline]
    pub fn remainder(self) -> Option<I::Item> {
        self.last_elem
    }
}

/// A trait to create a `Pair` adaptor from an iterator.
pub trait Pairable: Iterator {
    fn pair(self) -> Pair<Self>
    where
        Self: Sized,
    {
        Pair {
            iter: self,
            last_elem: None,
        }
    }
}

impl<I: Iterator> Pairable for I {}
