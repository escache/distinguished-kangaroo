//! Profanity weak-seed key derivation and hash160 helpers.
//!
//! **Word-order assumption:** the default `W0High` interpretation follows the
//! natural C/OpenCL cl_ulong4-to-256-bit interpretation used by this tool:
//! `w0 || w1 || w2 || w3`, with each word in big-endian byte order.  The
//! alternate `W0Low` mode reverses the four words for cross-checking builds
//! where the vector's first word is treated as the least-significant word.

use ripemd::Ripemd160;
use secp256k1::{PublicKey, Secp256k1, SecretKey, Signing};
use sha2::{Digest, Sha256};

pub const CURVE_N: [u8; 32] = [
    0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xfe,
    0xba, 0xae, 0xdc, 0xe6, 0xaf, 0x48, 0xa0, 0x3b, 0xbf, 0xd2, 0x5e, 0x8c, 0xd0, 0x36, 0x41, 0x41,
];

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WordOrder {
    W0High,
    W0Low,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Variant {
    Comp,
    Uncomp,
    P2sh,
}

pub struct Mt19937_64 {
    state: [u64; 312],
    index: usize,
}

impl Mt19937_64 {
    pub fn new(seed: u64) -> Self {
        let mut state = [0u64; 312];
        state[0] = seed;
        for i in 1..312 {
            state[i] = 6364136223846793005u64
                .wrapping_mul(state[i - 1] ^ (state[i - 1] >> 62))
                .wrapping_add(i as u64);
        }
        Self { state, index: 312 }
    }
    fn twist(&mut self) {
        for i in 0..312 {
            let x = (self.state[i] & 0xffffffff80000000) | (self.state[(i + 1) % 312] & 0x7fffffff);
            self.state[i] = self.state[(i + 156) % 312]
                ^ (x >> 1)
                ^ if x & 1 != 0 { 0xb5026f5aa96619e9 } else { 0 };
        }
        self.index = 0;
    }
    pub fn next_u64(&mut self) -> u64 {
        if self.index >= 312 {
            self.twist();
        }
        let mut y = self.state[self.index];
        self.index += 1;
        y ^= (y >> 29) & 0x5555555555555555;
        y ^= (y << 17) & 0x71d67fffeda60000;
        y ^= (y << 37) & 0xfff7eee000000000;
        y ^= y >> 43;
        y
    }
}

fn ge_n(k: &[u8; 32]) -> bool {
    for (a, b) in k.iter().zip(CURVE_N.iter()) {
        if a > b {
            return true;
        }
        if a < b {
            return false;
        }
    }
    true
}

pub fn profanity_privkey(seed: u32, order: WordOrder) -> Option<[u8; 32]> {
    let mut mt = Mt19937_64::new(seed as u64);
    let words = [mt.next_u64(), mt.next_u64(), mt.next_u64(), mt.next_u64()];
    let indices = match order {
        WordOrder::W0High => [0, 1, 2, 3],
        WordOrder::W0Low => [3, 2, 1, 0],
    };
    let mut key = [0u8; 32];
    for (i, &idx) in indices.iter().enumerate() {
        key[i * 8..i * 8 + 8].copy_from_slice(&words[idx].to_be_bytes());
    }
    if key == [0u8; 32] || ge_n(&key) {
        None
    } else {
        Some(key)
    }
}

pub fn add_offset(mut key: [u8; 32], offset: u64) -> Option<[u8; 32]> {
    let mut carry = offset as u128;
    for i in (0..32).rev() {
        let v = key[i] as u128 + (carry & 255);
        key[i] = v as u8;
        carry = (carry >> 8) + (v >> 8);
    }
    if carry != 0 || key == [0u8; 32] || ge_n(&key) {
        None
    } else {
        Some(key)
    }
}

pub fn hash160(data: &[u8]) -> [u8; 20] {
    let sha = Sha256::digest(data);
    let digest = Ripemd160::digest(sha);
    let mut out = [0u8; 20];
    out.copy_from_slice(&digest);
    out
}

pub struct Derived {
    pub comp: [u8; 20],
    pub uncomp: [u8; 20],
    pub p2sh: [u8; 20],
}

pub fn derive_with<C: Signing>(secp: &Secp256k1<C>, key: &[u8; 32]) -> Option<Derived> {
    let secret = SecretKey::from_byte_array(*key).ok()?;
    let pubkey = PublicKey::from_secret_key(&secp, &secret);
    let comp = hash160(&pubkey.serialize());
    let uncomp = hash160(&pubkey.serialize_uncompressed());
    let mut redeem = [0u8; 22];
    redeem[0] = 0;
    redeem[1] = 20;
    redeem[2..].copy_from_slice(&comp);
    Some(Derived {
        comp,
        uncomp,
        p2sh: hash160(&redeem),
    })
}

pub fn derive(key: &[u8; 32]) -> Option<Derived> {
    let secp = Secp256k1::signing_only();
    derive_with(&secp, key)
}

pub fn base58check(version: u8, payload: &[u8; 20]) -> String {
    const ALPHABET: &[u8] = b"123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
    let mut body = Vec::with_capacity(25);
    body.push(version);
    body.extend_from_slice(payload);
    let first = Sha256::digest(&body);
    let second = Sha256::digest(first);
    body.extend_from_slice(&second[..4]);
    let zeros = body.iter().take_while(|&&x| x == 0).count();
    // Use a byte-vector division because the 25-byte value exceeds u32.
    let mut digits = body;
    let mut encoded = Vec::new();
    while digits.iter().any(|&x| x != 0) {
        let mut rem = 0u16;
        for d in digits.iter_mut() {
            let v = (rem << 8) + *d as u16;
            *d = (v / 58) as u8;
            rem = v % 58;
        }
        encoded.push(ALPHABET[rem as usize] as char);
    }
    encoded.extend(std::iter::repeat('1').take(zeros));
    encoded.iter().rev().collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn mt19937_64_reference_vector() {
        let mut mt = Mt19937_64::new(5489);
        let mut value = 0;
        for _ in 0..10_000 {
            value = mt.next_u64();
        }
        assert_eq!(value, 9981545732273789042);
    }
    #[test]
    fn base58_known_payload() {
        let h = [0u8; 20];
        assert_eq!(base58check(0, &h), "1111111111111111111114oLvT2");
    }
}
