// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Unusual Character Query
// Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
// Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
// Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/014.rs  SHA256: 733682683c36f7091b64eb2d40c4e721a83b68c16cf8217fa1aec5bfbe99e608
use core::fmt;
use std::intrinsics;
use std::io::{Error, ErrorKind, Result as IoResult};
use std::mem::transmute;

use network::serialize::Serializable;

/// Little-endian 256-bit integer
#[repr(C)]
pub struct Uint256(pub [u64; 4]);

impl Uint256 {
    /// Constructs a Uint256 from a u64, with the remaining words set to zero.
    pub fn from_u64(init: u64) -> Uint256 {
        Uint256([init, 0, 0, 0])
    }

    /// Returns the least number of bits needed to represent the number.
    pub fn bits(&self) -> usize {
        let &Uint256(ref arr) = self;
        if arr[3] > 0 {
            256 - unsafe { intrinsics::ctlz64(arr[3]) } as usize
        } else if arr[2] > 0 {
            192 - unsafe { intrinsics::ctlz64(arr[2]) } as usize
        } else if arr[1] > 0 {
            128 - unsafe { intrinsics::ctlz64(arr[1]) } as usize
        } else {
            64 - unsafe { intrinsics::ctlz64(arr[0]) } as usize
        }
    }

    /// Returns true if the bit at the specified index is set.
    pub fn bit_value(&self, index: usize) -> bool {
        let &Uint256(ref arr) = self;
        arr[index / 64] & (1 << (index % 64)) != 0
    }

    /// Shifts the number left by `shift` bits.
    pub fn shl(&self, shift: usize) -> Uint256 {
        let &Uint256(ref original) = self;
        let mut ret = [0u64; 4];
        let word_shift = shift / 64;
        let bit_shift = shift % 64;
        for i in 0..4 {
            if i + word_shift < 4 {
                ret[i + word_shift] |= original[i] << bit_shift;
            }
            if bit_shift > 0 && i + word_shift + 1 < 4 {
                ret[i + word_shift + 1] |= original[i] >> (64 - bit_shift);
            }
        }
        Uint256(ret)
    }

    /// Shifts the number right by `shift` bits.
    pub fn shr(&self, shift: usize) -> Uint256 {
        let &Uint256(ref original) = self;
        let mut ret = [0u64; 4];
        let word_shift = shift / 64;
        let bit_shift = shift % 64;
        for i in 0..4 {
            if i >= word_shift {
                ret[i - word_shift] |= original[i] >> bit_shift;
            }
            if bit_shift > 0 && i >= word_shift + 1 {
                ret[i - word_shift - 1] |= original[i] << (64 - bit_shift);
            }
        }
        Uint256(ret)
    }

    /// Negates the number in-place (bitwise inversion).
    pub fn bit_inv(&mut self) {
        let Uint256(ref mut arr) = *self;
        for i in 0..4 {
            arr[i] = !arr[i];
        }
    }

    /// Adds another Uint256 to self, returning the result.
    pub fn add(&self, other: &Uint256) -> Uint256 {
        let &Uint256(ref me) = self;
        let &Uint256(ref you) = other;
        let mut ret = [0u64; 4];
        let mut carry = 0u64;
        for i in 0..4 {
            let (sum, overflow) = me[i].overflowing_add(you[i]);
            let (sum, overflow2) = sum.overflowing_add(carry);
            ret[i] = sum;
            carry = (if overflow { 1 } else { 0 }) + (if overflow2 { 1 } else { 0 });
        }
        Uint256(ret)
    }

    /// Subtracts `other` from self, returning the result.
    pub fn sub(&self, other: &Uint256) -> Uint256 {
        let mut neg = *other;
        neg.bit_inv();
        neg.increment();
        self.add(&neg)
    }

    /// Divides self by `other`, returning the quotient.
    pub fn div(&self, other: &Uint256) -> Uint256 {
        let mut dividend = *self;
        let mut divisor = *other;
        let mut quotient = [0u64; 4];

        let dividend_bits = self.bits();
        let divisor_bits = other.bits();

        assert!(divisor_bits != 0, "Division by zero");

        if dividend_bits < divisor_bits {
            return Uint256(quotient);
        }

        let mut shift = dividend_bits - divisor_bits;
        divisor = divisor.shl(shift);
        loop {
            if dividend >= divisor {
                quotient[shift / 64] |= 1 << (shift % 64);
                dividend = dividend.sub(&divisor);
            }
            if shift == 0 {
                break;
            }
            divisor = divisor.shr(1);
            shift -= 1;
        }

        Uint256(quotient)
    }

    /// Increments self by one.
    pub fn increment(&mut self) {
        let Uint256(ref mut arr) = *self;
        arr[0] = arr[0].wrapping_add(1);
        if arr[0] == 0 {
            arr[1] = arr[1].wrapping_add(1);
            if arr[1] == 0 {
                arr[2] = arr[2].wrapping_add(1);
                if arr[2] == 0 {
                    arr[3] = arr[3].wrapping_add(1);
                }
            }
        }
    }

    /// Multiplies self by a u32 value.
    pub fn mul_u32(&self, other: u32) -> Uint256 {
        let &Uint256(ref arr) = self;
        let mut carry = [0u64; 4];
        let mut ret = [0u64; 4];
        for i in 0..4 {
            let product = (arr[i] as u128) * (other as u128);
            ret[i] = product as u64;
            if i < 3 {
                carry[i + 1] = (product >> 64) as u64;
            }
        }
        Uint256(ret).add(&Uint256(carry))
    }
}

impl PartialEq for Uint256 {
    fn eq(&self, other: &Uint256) -> bool {
        self.0 == other.0
    }
}

impl Eq for Uint256 {}

use std::cmp::Ordering;
impl PartialOrd for Uint256 {
    fn partial_cmp(&self, other: &Uint256) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

impl Ord for Uint256 {
    fn cmp(&self, other: &Uint256) -> Ordering {
        let Uint256(ref a) = *self;
        let Uint256(ref b) = *other;
        for i in (0..4).rev() {
            if a[i] < b[i] { return Ordering::Less; }
            if a[i] > b[i] { return Ordering::Greater; }
        }
        Ordering::Equal
    }
}

impl fmt::Debug for Uint256 {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        // For debugging, simply print the serialized bytes.
        write!(f, "{:?}", self.serialize())
    }
}

impl fmt::Display for Uint256 {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        // Display as a hexadecimal string in little-endian.
        let mut buf = [0u8; 64];
        for (i, &byte) in self.0.iter().rev().enumerate() {
            buf[2 * i] = from_digit((byte / 16) as u32, 16).unwrap() as u8;
            buf[2 * i + 1] = from_digit((byte % 16) as u32, 16).unwrap() as u8;
        }
        write!(f, "{}", std::str::from_utf8(&buf).unwrap())
    }
}

impl Serializable for Uint256 {
    fn serialize(&self) -> Vec<u8> {
        // Transmute Uint256 to [u8; 32] and serialize that.
        let bytes: [u8; 32] = unsafe { transmute(*self) };
        bytes.to_vec().serialize()
    }

    fn deserialize<I: Iterator<u8>>(iter: I) -> IoResult<Uint256> {
        let bytes: [u8; 32] = Serializable::deserialize(iter.by_ref())?;
        Ok(unsafe { transmute(bytes) })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use network::serialize::Serializable;

    #[test]
    pub fn uint256_bits_test() {
        assert_eq!(Uint256::from_u64(255).bits(), 8);
        assert_eq!(Uint256::from_u64(256).bits(), 9);
        assert_eq!(Uint256::from_u64(300).bits(), 9);
        assert_eq!(Uint256::from_u64(60000).bits(), 16);
        assert_eq!(Uint256::from_u64(70000).bits(), 17);

        let mut shl = Uint256::from_u64(70000);
        shl = shl.shl(100);
        assert_eq!(shl.bits(), 117);
        shl = shl.shl(100);
        assert_eq!(shl.bits(), 217);
        shl = shl.shl(100);
        assert_eq!(shl.bits(), 0);
        
        // Bit set check
        assert!(!Uint256::from_u64(10).bit_value(0));
        assert!(Uint256::from_u64(10).bit_value(1));
        assert!(!Uint256::from_u64(10).bit_value(2));
        assert!(Uint256::from_u64(10).bit_value(3));
        assert!(!Uint256::from_u64(10).bit_value(4));
    }

    #[test]
    pub fn uint256_comp_test() {
        let small = Uint256([10u64, 0, 0, 0]);
        let big = Uint256([0x8C8C3EE70C644118u64, 0x0209E7378231E632, 0, 0]);
        let bigger = Uint256([0x9C8C3EE70C644118u64, 0x0209E7378231E632, 0, 0]);
        let biggest = Uint256([0x5C8C3EE70C644118u64, 0x0209E7378231E632, 0, 1]);

        assert!(small < big);
        assert!(big < bigger);
        assert!(bigger < biggest);
        assert!(bigger <= biggest);
        assert!(biggest <= biggest);
        assert!(bigger >= big);
        assert!(bigger >= small);
        assert!(small <= small);
    }

    #[test]
    pub fn uint256_arithmetic_test() {
        let init = Uint256::from_u64(0xDEADBEEFDEADBEEF);
        let copy = init;
        let add = init.add(&copy);
        assert_eq!(add, Uint256([0xBD5B7DDFBD5B7DDEu64, 1, 0, 0]));
        let shl = add.shl(88);
        assert_eq!(shl, Uint256([0, 0xDFBD5B7DDE000000, 0x1BD5B7D, 0]));
        let shr = shl.shr(40);
        assert_eq!(shr, Uint256([0x7DDE000000000000u64, 0x0001BD5B7DDFBD5B, 0, 0]));
        let mut incr = shr;
        incr.increment();
        assert_eq!(incr, Uint256([0x7DDE000000000001u64, 0x0001BD5B7DDFBD5B, 0, 0]));
        let sub = incr.sub(&init);
        assert_eq!(sub, Uint256([0x9F30411021524112u64, 0x0001BD5B7DDFBD5A, 0, 0]));
        let mult = sub.mul_u32(300);
        assert_eq!(mult, Uint256([0x8C8C3EE70C644118u64, 0x0209E7378231E632, 0, 0]));
        assert_eq!(Uint256::from_u64(105).div(&Uint256::from_u64(5)), Uint256::from_u64(21));
        let div = mult.div(&Uint256::from_u64(300));
        assert_eq!(div, Uint256([0x9F30411021524112u64, 0x0001BD5B7DDFBD5A, 0, 0]));
    }

    #[test]
    pub fn uint256_serialize_test() {
        let start1 = Uint256([0x8C8C3EE70C644118u64, 0x0209E7378231E632, 0, 0]);
        let start2 = Uint256([0x8C8C3EE70C644118u64, 0x0209E7378231E632, 0xABCD, 0xFFFF]);
        let serial1 = start1.serialize();
        let serial2 = start2.serialize();
        let end1: IoResult<Uint256> = Serializable::deserialize(serial1.iter().copied());
        let end2: IoResult<Uint256> = Serializable::deserialize(serial2.iter().copied());
        assert_eq!(end1, Ok(start1));
        assert_eq!(end2, Ok(start2));
    }
}
