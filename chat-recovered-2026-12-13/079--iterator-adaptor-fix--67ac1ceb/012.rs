// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Iterator adaptor fix
// Conversation ID: 67ac1ceb-fa74-8004-afbe-635c112f7659
// Created: 2025-02-12T04:00:44.246508+00:00  Concepts: Kangaroo/BSGS/Pollard
// Export path: scripts/1917--iterator-adaptor-fix--67ac1ceb-fa74-8004-afbe-635c112f7659/030.rs  SHA256: ef03fb9152f75453f01fdfddf288d98e69ca32d3fdacd02b6f26a0ee349be71a
#![allow(dead_code)]
#![allow(unused_imports)]

// Crate-level doc attributes belong here (in the crate root).
#![doc(html_logo_url = "https://www.wpsoftware.net/rustdoc/logo.png", 
       html_favicon_url = "https://www.wpsoftware.net/rustdoc/favicon.ico")]

use std::marker::PhantomData;

/// Module containing custom iterator adaptors.
pub mod iterators {
    use std::marker::PhantomData;

    /// An iterator that always returns `None`.
    ///
    /// The generic parameter `T` is tracked via PhantomData.
    pub struct NullIterator<T> {
        _marker: PhantomData<T>,
    }

    impl<T> NullIterator<T> {
        /// Creates a new `NullIterator`.
        pub fn new() -> Self {
            NullIterator {
                _marker: PhantomData,
            }
        }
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
            // This adaptor will produce at most `n_elems` items.
            (0, Some(self.n_elems))
        }
    }

    impl<I> FixedTake<I> {
        /// Constructs a new FixedTake iterator wrapping `iter`, expecting `n_elems` items.
        pub fn new(iter: I, n_elems: usize) -> Self {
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
}

fn main() {
    use iterators::*;

    // Demonstrate NullIterator: it always returns None.
    let mut null_iter: iterators::NullIterator<u32> = iterators::NullIterator::new();
    assert_eq!(null_iter.next(), None);
    println!("NullIterator works: next() returns None");

    // Demonstrate FixedTake:
    let v = vec![10, 20, 30, 40, 50];
    let mut fixed_take = v.into_iter().fixed_take(3);
    let first_three: Vec<_> = fixed_take.by_ref().collect();
    println!("FixedTake collected: {:?}", first_three);
    println!("FixedTake is_err: {}", fixed_take.is_err());
    println!("FixedTake remaining: {}", fixed_take.remaining());

    // Demonstrate Pair:
    let numbers = vec![1, 2, 3, 4, 5];
    let mut pair_iter = numbers.into_iter().pair();
    while let Some(pair) = pair_iter.next() {
        println!("Pair: {:?}", pair);
    }
    // Demonstrate remainder in Pair when the count is odd.
    let numbers2 = vec![1, 2, 3, 4, 5, 6];
    let pair_iter2 = numbers2.into_iter().pair();
    println!("Remainder of Pair: {:?}", pair_iter2.remainder());
    
    println!("All iterator adaptors demonstrated successfully.");
}
