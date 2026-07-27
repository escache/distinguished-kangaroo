use csv::Reader;
use num_bigint::BigUint;
use num_traits::{One, Zero};
use rayon::prelude::*;
use std::env;
use std::fs::File;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Instant;

/// 64-bit Mersenne Twister (std::mt19937_64) used by Profanity.
struct MT19937_64 {
    mt: [u64; 312],
    index: usize,
}

impl MT19937_64 {
    const NN: usize = 312;
    const MM: usize = 156;
    const MATRIX_A: u64 = 0xB5026F5AA96619E9;
    const UPPER_MASK: u64 = 0xFFFFFFFF80000000;
    const LOWER_MASK: u64 = 0x7FFFFFFF;

    fn new(seed: u64) -> Self {
        let mut mt = [0u64; 312];
        mt[0] = seed;
        for i in 1..312 {
            mt[i] = 6364136223846793005u64
                .wrapping_mul(mt[i - 1] ^ (mt[i - 1] >> 62))
                .wrapping_add(i as u64);
        }
        Self { mt, index: 312 }
    }

    fn next(&mut self) -> u64 {
        if self.index >= Self::NN {
            for i in 0..Self::NN {
                let x = (self.mt[i] & Self::UPPER_MASK)
                    .wrapping_add(self.mt[(i + 1) % Self::NN] & Self::LOWER_MASK);
                let mut x_a = x >> 1;
                if x % 2 != 0 {
                    x_a ^= Self::MATRIX_A;
                }
                self.mt[i] = self.mt[(i + Self::MM) % Self::NN] ^ x_a;
            }
            self.index = 0;
        }
        let mut y = self.mt[self.index];
        y ^= (y >> 29) & 0x5555555555555555u64;
        y ^= (y << 17) & 0x71D67FFFEDA60000u64;
        y ^= (y << 37) & 0xFFF7EEE000000000u64;
        y ^= y >> 43;
        self.index += 1;
        y
    }
}

/// Profanity's vulnerable seed expansion: 32-bit seed -> four mt19937_64 words -> 256-bit key.
fn profanity_base(seed: u32) -> BigUint {
    let mut rng = MT19937_64::new(seed as u64);
    let w0 = BigUint::from(rng.next());
    let w1 = BigUint::from(rng.next());
    let w2 = BigUint::from(rng.next());
    let w3 = BigUint::from(rng.next());
    (w3 << 192) | (w2 << 128) | (w1 << 64) | w0
}

/// Load solved puzzle keys from the CSV.
fn load_targets(path: &str) -> Vec<(u16, BigUint)> {
    let file = File::open(path).expect("failed to open puzzle CSV");
    let mut rdr = Reader::from_reader(file);
    let mut out = Vec::new();
    for result in rdr.records() {
        let rec = result.expect("bad CSV row");
        let bits: u16 = rec[0].parse().expect("bits parse");
        let priv_hex = rec.get(7).unwrap_or("").trim();
        if priv_hex.is_empty() {
            continue;
        }
        let pk = BigUint::parse_bytes(priv_hex.as_bytes(), 16).expect("private key parse");
        out.push((bits, pk));
    }
    out.sort_by_key(|(bits, _)| *bits);
    out
}

/// Check whether a single seed can produce the known keys through the creator mask
/// with *one* shared offset and consecutive generated keys.
///
/// Model: for each target i (sorted by bit length), require
///   puzzle_mask(base + offset + i, bits_i) == target_i
///
/// We maintain `offset` modulo 2^(max_bits-1) seen so far (CRT over powers of two).
/// If a new congruence is incompatible, the seed is rejected immediately.
fn check_chain(base: &BigUint, targets: &[(u16, BigUint)]) -> Option<(BigUint, BigUint)> {
    let mut offset_mod: BigUint = BigUint::zero();
    let mut modulus = BigUint::one(); // 2^0

    for (i, (bits, target)) in targets.iter().enumerate() {
        let bits = *bits as u64;
        let m = BigUint::one() << (bits - 1);
        let target_low = target - (BigUint::one() << (bits - 1));
        let gen_const = base + i;
        let gen_mod = &gen_const % &m;
        let required_offset = if target_low >= gen_mod {
            &target_low - &gen_mod
        } else {
            &m + &target_low - &gen_mod
        };

        // Current offset must agree with this new congruence modulo the old modulus.
        if modulus > BigUint::one() {
            let mask = &modulus - BigUint::one();
            let required_low = &required_offset & &mask;
            if required_low != offset_mod {
                return None;
            }
        }

        offset_mod = required_offset;
        modulus = m;
    }

    Some((offset_mod, modulus))
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let csv_path = args.get(1).map(|s| s.as_str()).unwrap_or("data/puzzle_targets.csv");
    let start_seed: u64 = args
        .get(2)
        .and_then(|s| s.parse().ok())
        .unwrap_or(0);
    let end_seed: u64 = args
        .get(3)
        .and_then(|s| s.parse().ok())
        .unwrap_or(1u64 << 32);
    let threads: usize = args
        .get(4)
        .and_then(|s| s.parse().ok())
        .unwrap_or(0);
    let max_offset: u64 = args
        .get(5)
        .and_then(|s| s.parse().ok())
        .unwrap_or(0);

    if threads > 0 {
        rayon::ThreadPoolBuilder::new()
            .num_threads(threads)
            .build_global()
            .unwrap();
    }

    let targets = load_targets(csv_path);
    println!("Loaded {} solved puzzle targets", targets.len());
    println!("Scanning seeds {:#010x}..{:#010x}", start_seed, end_seed);

    let checked = AtomicU64::new(0);
    let candidates = AtomicU64::new(0);
    let t0 = Instant::now();
    let report_every = 1_000_000u64;

    let max_offset_big = if max_offset > 0 {
        Some(BigUint::from(max_offset))
    } else {
        None
    };

    (start_seed..end_seed).into_par_iter().for_each(|seed| {
        let base = profanity_base(seed as u32);
        if let Some((offset, modulus)) = check_chain(&base, &targets) {
            // If a max offset is given, require the smallest absolute representative to fit.
            let keep = if let Some(limit) = &max_offset_big {
                let alt = if &offset == &BigUint::zero() {
                    BigUint::zero()
                } else {
                    &modulus - &offset
                };
                let min_abs = if offset <= alt { offset.clone() } else { alt };
                &min_abs <= limit
            } else {
                true
            };
            if keep {
                candidates.fetch_add(1, Ordering::Relaxed);
                println!("CANDIDATE seed={:#010x} offset={}", seed, offset);
            }
        }
        let n = checked.fetch_add(1, Ordering::Relaxed) + 1;
        if n % report_every == 0 {
            let elapsed = t0.elapsed().as_secs_f64();
            let rate = n as f64 / elapsed;
            println!(
                "... checked {}M seeds, candidates={}, {:.2} seeds/s",
                n / 1_000_000,
                candidates.load(Ordering::Relaxed),
                rate
            );
        }
    });

    let elapsed = t0.elapsed().as_secs_f64();
    println!(
        "Done. Checked {} seeds in {:.2}s ({:.2} seeds/s), candidates={}",
        checked.load(Ordering::Relaxed),
        elapsed,
        checked.load(Ordering::Relaxed) as f64 / elapsed,
        candidates.load(Ordering::Relaxed)
    );
}
