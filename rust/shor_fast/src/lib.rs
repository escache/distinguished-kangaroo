//! Baby-step/giant-step multiplicative order in Rust.
//!
//! Mirrors the iterative-deepening BSGS in `shor_sim.core._order_bsgs` but uses
//! native `BigUint` modular arithmetic to avoid Python per-op overhead.

use num_bigint::{BigInt, BigUint};
use num_integer::Integer;
use num_traits::{One, Signed, Zero};
use std::collections::HashMap;

/// Return the multiplicative order of `a` modulo `n`, or `None` if `gcd(a,n) != 1`
/// or `max_steps` modular multiplications are exceeded.
pub fn multiplicative_order_bsgs(
    a: &BigUint,
    n: &BigUint,
    max_steps: Option<u64>,
) -> Option<BigUint> {
    if n < &BigUint::from(2u32) {
        return None;
    }
    let a = a.mod_floor(n);
    if a.is_zero() {
        return None;
    }
    if !a.gcd(n).is_one() {
        return None;
    }
    if a.is_one() {
        return Some(BigUint::one());
    }

    let a_inv = mod_inverse(&a, n)?;
    let mut ops: u64 = 0;
    let one = BigUint::one();

    let mut baby: HashMap<BigUint, u64> = HashMap::new();
    baby.insert(one.clone(), 0);
    let mut cur = a.clone();
    let mut built: u64 = 1;
    let mut m: u64 = 2;

    loop {
        while built < m {
            if cur.is_one() {
                return Some(BigUint::from(built));
            }
            baby.entry(cur.clone()).or_insert(built);
            cur = (&cur * &a) % n;
            built += 1;
            ops += 1;
            if max_steps.is_some_and(|cap| ops > cap) {
                return None;
            }
        }

        let factor = a_inv.modpow(&BigUint::from(m), n);
        let mut gamma = factor.clone();
        let mut i: u64 = 1;
        while i <= m {
            if let Some(&j) = baby.get(&gamma) {
                return Some(BigUint::from(i * m + j));
            }
            gamma = (&gamma * &factor) % n;
            i += 1;
            ops += 1;
            if max_steps.is_some_and(|cap| ops > cap) {
                return None;
            }
        }

        let m2 = BigUint::from(m) * BigUint::from(m);
        if m2 >= *n {
            return None;
        }
        m *= 2;
    }
}

fn mod_inverse(a: &BigUint, n: &BigUint) -> Option<BigUint> {
    let a_i = BigInt::from(a.clone());
    let n_i = BigInt::from(n.clone());
    let mut inv = a_i.modinv(&n_i)?;
    if inv.is_negative() {
        inv += &n_i;
    }
    inv.to_biguint()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ord(a: u64, n: u64) -> Option<u64> {
        multiplicative_order_bsgs(&BigUint::from(a), &BigUint::from(n), None).and_then(|r| {
            let digits = r.to_u64_digits();
            if digits.len() == 1 {
                Some(digits[0])
            } else {
                None
            }
        })
    }

    #[test]
    fn basic_orders() {
        assert_eq!(ord(2, 15), Some(4));
        assert_eq!(ord(3, 7), Some(6));
        assert_eq!(ord(10, 11), Some(2));
    }

    #[test]
    fn non_coprime() {
        assert_eq!(
            multiplicative_order_bsgs(&BigUint::from(6u32), &BigUint::from(9u32), None),
            None
        );
    }

    #[test]
    fn larger_semiprime() {
        let n: u64 = 35909;
        let a: u64 = 7259;
        let r = ord(a, n).unwrap();
        assert_eq!(BigUint::from(a).modpow(&BigUint::from(r), &BigUint::from(n)), BigUint::one());
    }
}

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

#[pyfunction]
#[pyo3(signature = (a, n, max_steps=None))]
fn order_bsgs(a: u64, n: u64, max_steps: Option<u64>) -> PyResult<Option<u64>> {
    let r = multiplicative_order_bsgs(&BigUint::from(a), &BigUint::from(n), max_steps);
    match r {
        None => Ok(None),
        Some(v) => {
            let digits = v.to_u64_digits();
            if digits.len() == 1 {
                Ok(Some(digits[0]))
            } else {
                Err(PyValueError::new_err("order exceeds u64; use order_bsgs_big"))
            }
        }
    }
}

#[pyfunction]
#[pyo3(signature = (a, n, max_steps=None))]
fn order_bsgs_big(a: String, n: String, max_steps: Option<u64>) -> PyResult<Option<String>> {
    let a = BigUint::parse_bytes(a.as_bytes(), 10)
        .ok_or_else(|| PyValueError::new_err("invalid a"))?;
    let n = BigUint::parse_bytes(n.as_bytes(), 10)
        .ok_or_else(|| PyValueError::new_err("invalid n"))?;
    Ok(multiplicative_order_bsgs(&a, &n, max_steps).map(|r| r.to_string()))
}

#[pymodule]
fn shor_fast(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(order_bsgs, m)?)?;
    m.add_function(wrap_pyfunction!(order_bsgs_big, m)?)?;
    Ok(())
}
