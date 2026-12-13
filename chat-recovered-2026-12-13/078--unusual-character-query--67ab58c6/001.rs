// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Unusual Character Query
// Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
// Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
// Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/001.rs  SHA256: 5732a52ca5c7ca5d75841994a6a960a6964b831c091f903e7396ac62dbde17eb
use std::fmt::Debug;
use std::io::{Error, ErrorKind, Result};

use crate::network::serialize::{Serializable, SerializeIter};
use crate::util::misc::prepend_err;

/// # Patricia/Radix Trie
///
/// A Patricia trie is a trie in which nodes with only one child are merged with that
/// child to save space. This implementation uses a key represented as a slice of booleans.
pub struct PatriciaTree<T> {
    data: Option<T>,
    child_l: Option<Box<PatriciaTree<T>>>,
    child_r: Option<Box<PatriciaTree<T>>>,
    // The "skip prefix" stored at this node: a sequence of bits (as bools) that
    // represent the part of the key stored in this node.
    skip_prefix: Vec<bool>,
}

impl<T> PatriciaTree<T> {
    /// Constructs a new, empty Patricia trie.
    pub fn new() -> Self {
        PatriciaTree {
            data: None,
            child_l: None,
            child_r: None,
            skip_prefix: Vec::new(),
        }
    }

    /// Looks up a value by exactly matching `key`.
    pub fn lookup(&self, key: &[bool]) -> Option<&T> {
        // Compare the node's skip_prefix with the beginning of the key.
        fn recurse<'a, T>(tree: &'a PatriciaTree<T>, key: &[bool]) -> Option<&'a T> {
            let sp = &tree.skip_prefix;
            if key.len() < sp.len() || sp != &key[..sp.len()] {
                return None;
            }
            let remaining = &key[sp.len()..];
            if remaining.is_empty() {
                return tree.data.as_ref();
            }
            let next_bit = remaining[0];
            let child = if next_bit { &tree.child_r } else { &tree.child_l };
            child.as_ref().and_then(|child| recurse(child, &remaining[1..]))
        }
        recurse(self, key)
    }

    /// Inserts a value with key `key`. Returns true on success.
    /// If a value is already stored for `key`, it does nothing and returns false.
    pub fn insert(&mut self, key: &[bool], value: T) -> bool {
        fn recurse<T>(tree: &mut PatriciaTree<T>, key: &[bool], value: T) -> bool {
            let sp = &tree.skip_prefix;
            let common = sp.iter().zip(key).take_while(|(a, b)| a == b).count();

            // Case 1: The key diverges in the middle of this node’s skip_prefix.
            if common < sp.len() {
                // Split this node.
                let remaining_sp = sp[common..].to_vec();
                let old_data = tree.data.take();
                let old_child_l = tree.child_l.take();
                let old_child_r = tree.child_r.take();
                // Shorten the current node's skip_prefix.
                tree.skip_prefix.truncate(common);

                // Create a child for the old data, using the remaining part of sp.
                if !remaining_sp.is_empty() {
                    let branch_bit = remaining_sp[0];
                    let new_sp = remaining_sp[1..].to_vec();
                    let old_child = PatriciaTree {
                        data: old_data,
                        child_l: old_child_l,
                        child_r: old_child_r,
                        skip_prefix: new_sp,
                    };
                    if branch_bit {
                        tree.child_r = Some(Box::new(old_child));
                    } else {
                        tree.child_l = Some(Box::new(old_child));
                    }
                }
                // Now insert the new value as a new branch.
                if key.len() > common {
                    let new_branch_bit = key[common];
                    let new_sp = key[common + 1..].to_vec();
                    let new_child = PatriciaTree {
                        data: Some(value),
                        child_l: None,
                        child_r: None,
                        skip_prefix: new_sp,
                    };
                    if new_branch_bit {
                        tree.child_r = Some(Box::new(new_child));
                    } else {
                        tree.child_l = Some(Box::new(new_child));
                    }
                    return true;
                } else {
                    // The key exactly equals the common prefix.
                    tree.data = Some(value);
                    return true;
                }
            }
            // Case 2: The node's skip_prefix is fully matched.
            if common == sp.len() {
                if key.len() == sp.len() {
                    // Exact match: if no data, insert; else fail.
                    if tree.data.is_none() {
                        tree.data = Some(value);
                        return true;
                    } else {
                        return false;
                    }
                } else if key.len() < sp.len() {
                    // The key is a prefix of the skip_prefix. Split so that current node becomes terminal.
                    let remaining_sp = sp[common..].to_vec();
                    let old_data = tree.data.take();
                    let old_child_l = tree.child_l.take();
                    let old_child_r = tree.child_r.take();
                    tree.skip_prefix.truncate(common);
                    tree.data = Some(value);
                    if !remaining_sp.is_empty() {
                        let branch_bit = remaining_sp[0];
                        let new_sp = remaining_sp[1..].to_vec();
                        let old_child = PatriciaTree {
                            data: old_data,
                            child_l: old_child_l,
                            child_r: old_child_r,
                            skip_prefix: new_sp,
                        };
                        if branch_bit {
                            tree.child_r = Some(Box::new(old_child));
                        } else {
                            tree.child_l = Some(Box::new(old_child));
                        }
                    }
                    return true;
                } else {
                    // key.len() > sp.len(): continue into the appropriate subtree.
                    let remaining_key = &key[sp.len()..];
                    let next_bit = remaining_key[0];
                    let child = if next_bit { &mut tree.child_r } else { &mut tree.child_l };
                    if let Some(ref mut child_node) = child {
                        return recurse(child_node, &remaining_key[1..], value);
                    } else {
                        let new_sp = remaining_key[1..].to_vec();
                        *child = Some(Box::new(PatriciaTree {
                            data: Some(value),
                            child_l: None,
                            child_r: None,
                            skip_prefix: new_sp,
                        }));
                        return true;
                    }
                }
            }
            // Fallback (should not be reached).
            false
        }
        recurse(self, key, value)
    }

    /// Deletes the value with key `key`, returning it on success.
    /// If no value exists for the key, returns None.
    pub fn delete(&mut self, key: &[bool]) -> Option<T> {
        // Returns (should_remove_this_node, deleted_value)
        fn recurse<T>(tree: &mut PatriciaTree<T>, key: &[bool]) -> (bool, Option<T>) {
            let sp = &tree.skip_prefix;
            if key.len() < sp.len() || sp != &key[..sp.len()] {
                return (false, None);
            }
            let remaining = &key[sp.len()..];
            if remaining.is_empty() {
                let ret = tree.data.take();
                match (tree.child_l.take(), tree.child_r.take()) {
                    (None, None) => (true, ret),
                    (Some(l), Some(r)) => {
                        tree.child_l = Some(l);
                        tree.child_r = Some(r);
                        (false, ret)
                    }
                    (None, Some(mut child)) | (Some(mut child), None) => {
                        tree.skip_prefix.push(!remaining.get(0).copied().unwrap_or(false));
                        tree.skip_prefix.extend(child.skip_prefix.iter());
                        tree.data = child.data.take();
                        tree.child_l = child.child_l.take();
                        tree.child_r = child.child_r.take();
                        (false, ret)
                    }
                }
            } else {
                let next_bit = remaining[0];
                let child = if next_bit { &mut tree.child_r } else { &mut tree.child_l };
                if let Some(ref mut child_node) = child {
                    let (remove_child, ret) = recurse(child_node, &remaining[1..]);
                    if remove_child {
                        *child = None;
                        if tree.data.is_none() {
                            if tree.child_l.is_some() ^ tree.child_r.is_some() {
                                let remaining_child = tree.child_l.take().or(tree.child_r.take()).unwrap();
                                tree.skip_prefix.push(!next_bit);
                                tree.skip_prefix.extend(remaining_child.skip_prefix.iter());
                                tree.data = remaining_child.data;
                                tree.child_l = remaining_child.child_l;
                                tree.child_r = remaining_child.child_r;
                            }
                        }
                    }
                    (false, ret)
                } else {
                    (false, None)
                }
            }
        }
        let (_, ret) = recurse(self, key);
        ret
    }
}

impl<T: Debug> PatriciaTree<T> {
    /// Prints the entire trie (for debugging purposes).
    pub fn print(&self) {
        fn recurse<T: Debug>(tree: &PatriciaTree<T>, depth: usize) {
            println!("{:indent$}{:?}: {:?}", "", tree.skip_prefix, tree.data, indent = depth);
            if let Some(ref left) = tree.child_l {
                println!("{:indent$}0", "", indent = depth + tree.skip_prefix.len());
                recurse(left, depth + tree.skip_prefix.len() + 1);
            }
            if let Some(ref right) = tree.child_r {
                println!("{:indent$}1", "", indent = depth + tree.skip_prefix.len());
                recurse(right, depth + tree.skip_prefix.len() + 1);
            }
        }
        recurse(self, 0);
    }
}

impl<T: Serializable + 'static> Serializable for PatriciaTree<T> {
    fn serialize(&self) -> Vec<u8> {
        let mut ret = Vec::new();
        // Serialize skip_prefix: true becomes 1, false becomes 0.
        ret.extend(self.skip_prefix.iter().map(|&b| b as u8));
        ret.extend(self.data.serialize().into_iter());
        ret.extend(self.child_l.serialize().into_iter());
        ret.extend(self.child_r.serialize().into_iter());
        ret
    }

    fn serialize_iter<'a>(&'a self) -> SerializeIter<'a> {
        SerializeIter {
            data_iter: None,
            sub_iter_iter: Box::new(
                vec![
                    &self.skip_prefix as &dyn Serializable,
                    &self.data as &dyn Serializable,
                    &self.child_l as &dyn Serializable,
                    &self.child_r as &dyn Serializable,
                ]
                .into_iter(),
            ),
            sub_iter: None,
            sub_started: false,
        }
    }

    fn deserialize<I: Iterator<u8>>(mut iter: I) -> Result<PatriciaTree<T>> {
        fn recurse<T: Serializable, I: Iterator<u8>>(iter: &mut I) -> Result<PatriciaTree<T>> {
            Ok(PatriciaTree {
                skip_prefix: prepend_err("skip_prefix", Serializable::deserialize(iter))?,
                data: prepend_err("data", Serializable::deserialize(iter))?,
                child_l: match iter.next() {
                    Some(1) => Some(Box::new(prepend_err("child_l", recurse(iter))?)),
                    Some(0) => None,
                    _ => {
                        return Err(Error::new(
                            ErrorKind::InvalidInput,
                            "Invalid input for child_l",
                        ))
                    }
                },
                child_r: match iter.next() {
                    Some(1) => Some(Box::new(prepend_err("child_r", recurse(iter))?)),
                    Some(0) => None,
                    _ => {
                        return Err(Error::new(
                            ErrorKind::InvalidInput,
                            "Invalid input for child_r",
                        ))
                    }
                },
            })
        }
        recurse(&mut iter)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn patricia_insert_lookup_delete_test() {
        let mut tree = PatriciaTree::new();
        let mut keys = vec![];
        // For testing we use simple 2-bit keys.
        for i in 0u32..5000 {
            // Create a key as a 2-element bool slice derived from the number.
            let key = vec![(i / 0x100) % 2 == 1, (i % 0x100) % 2 == 1];
            tree.insert(&key, i);
            keys.push(key);
        }
        // Check that all inserts are correct.
        for (n, key) in keys.iter().enumerate() {
            assert_eq!(tree.lookup(key), Some(&(n as u32)));
        }
        // Delete all odd-numbered nodes.
        for (n, key) in keys.iter().enumerate() {
            if n % 2 == 1 {
                assert_eq!(tree.delete(key), Some(n as u32));
            }
        }
        // Confirm correctness.
        for (n, key) in keys.iter().enumerate() {
            if n % 2 == 0 {
                assert_eq!(tree.lookup(key), Some(&(n as u32)));
            } else {
                assert_eq!(tree.lookup(key), None);
            }
        }
    }

    #[test]
    fn patricia_insert_substring_keys() {
        let mut tree = PatriciaTree::new();
        let mut keys = vec![];
        for i in 1u32..500 {
            let key = vec![(i / 0x100) % 2 == 1, (i % 0x100) % 2 == 1];
            tree.insert(&key, i * 1000);
            keys.push(key);
        }
        // Also test insertion and deletion at the root.
        for i in 0u32..10 {
            tree.insert(&[i % 2 == 1], i);
        }
        for i in 0u32..10 {
            assert_eq!(tree.lookup(&[i % 2 == 1]), Some(&i));
        }
        for i in 0u32..10 {
            assert_eq!(tree.delete(&[i % 2 == 1]), Some(i));
        }
        // Check that the other keys remain intact.
        for (n, key) in keys.iter().enumerate() {
            assert_eq!(tree.lookup(key), Some(&((n as u32 + 1) * 1000)));
        }
    }

    #[test]
    fn patricia_serialize_test() {
        let mut tree = PatriciaTree::new();
        let mut keys = vec![];
        for i in 0u32..2 {
            let key = vec![(i / 0x100) % 2 == 1, (i % 0x100) % 2 == 1];
            tree.insert(&key, i);
            keys.push(key);
        }
        let serialized = tree.serialize();
        let serialized_iter: Vec<u8> = tree.serialize_iter().collect();
        assert_eq!(serialized, serialized_iter);
        let deserialized: Result<PatriciaTree<u32>> =
            Serializable::deserialize(serialized.into_iter());
        assert!(deserialized.is_ok());
        let new_tree = deserialized.unwrap();
        for (n, key) in keys.iter().enumerate() {
            assert_eq!(new_tree.lookup(key), Some(&(n as u32)));
        }
    }
}
