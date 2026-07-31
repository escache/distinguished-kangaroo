use csv::Reader;
use num_bigint::BigUint;
use num_traits::{One, Zero};
use rayon::prelude::*;
use std::env;
use std::fs::{File, OpenOptions};
use std::io::Write;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Mutex;
use secp256k1::{PublicKey as SecpPublicKey, SecretKey as SecpSecretKey};
use std::time::{Instant, SystemTime, UNIX_EPOCH};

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

/// Load compressed public keys from the CSV (column 6, hex with 02/03 prefix).
fn load_pubkeys(path: &str) -> Vec<Option<Vec<u8>>> {
    let file = File::open(path).expect("failed to open puzzle CSV");
    let mut rdr = Reader::from_reader(file);
    let mut out = Vec::new();
    for result in rdr.records() {
        let rec = result.expect("bad CSV row");
        let pub_hex = rec.get(6).unwrap_or("").trim();
        if pub_hex.is_empty() {
            out.push(None);
        } else {
            out.push(hex::decode(pub_hex).ok());
        }
    }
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
///
enum Mode {
    Full,
    Hex,
    Prng,
    PrngExact,
}

/// Returns `Ok((offset, modulus))` if every target is consistent, otherwise `Err(i)`
/// where `i` is the index of the first target that broke the chain.
fn check_chain(
    base: &BigUint,
    targets: &[(u16, BigUint)],
    mode: &Mode,
    _masked: &[MaskedTarget],
) -> Result<(BigUint, BigUint), usize> {
    match mode {
        Mode::Hex => {
            for (i, (bits, target)) in targets.iter().enumerate() {
                let hex_digits = ((*bits as usize) + 3) / 4;
                let mask = (BigUint::one() << (4 * hex_digits)) - BigUint::one();
                let gen_val = (base + i) & &mask;
                let target_val = target & &mask;
                if gen_val != target_val {
                    return Err(i);
                }
            }
            Ok((BigUint::zero(), BigUint::one()))
        }
        Mode::Prng | Mode::PrngExact => unreachable!(),
        Mode::Full => {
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
                        return Err(i);
                    }
                }

                offset_mod = required_offset;
                modulus = m;
            }

            Ok((offset_mod, modulus))
        }
    }
}

/// Precomputed target for one puzzle: a mask, the masked target value,
/// the original full private key, and the compressed public key.
struct MaskedTarget {
    mask: BigUint,
    target: BigUint,
    full_target: BigUint,
    lo_mask: BigUint,
    lo_target: BigUint,
    hex_digits: usize,
    pubkey: Option<Vec<u8>>,
}

/// Format the lowest `hex_digits` hex digits of a BigUint, padded with leading zeros.
fn hex_low(value: &BigUint, hex_digits: usize) -> String {
    let s = value.to_str_radix(16);
    if s.len() >= hex_digits {
        s[s.len() - hex_digits..].to_string()
    } else {
        format!("{:0>width$}", s, width = hex_digits)
    }
}

/// Format a full 256-bit BigUint as a 64-character, zero-padded hex string.
fn hex_full(value: &BigUint) -> String {
    format!("{:0>64}", value.to_str_radix(16))
}

/// Convert a reduced scalar to a fixed 32-byte big-endian array.
fn scalar_to_32bytes(n: &BigUint) -> [u8; 32] {
    let mut out = [0u8; 32];
    let bytes = n.to_bytes_be();
    let len = bytes.len().min(32);
    out[32 - len..].copy_from_slice(&bytes[bytes.len() - len..]);
    out
}

/// Check a seed when each key is a fresh 256-bit draw from `mt19937_64`.
/// For puzzle i, draw four `mt19937_64` words to form the 256-bit private key
/// and compare its lowest `ceil(bits/4)*4` bits to the puzzle key.
fn check_prng_sequence(seed: u32, targets: &[MaskedTarget], exact: bool) -> usize {
    let mut rng = MT19937_64::new(seed as u64);
    for (i, mt) in targets.iter().enumerate() {
        let w0 = rng.next();
        let w1 = rng.next();
        let w2 = rng.next();
        let w3 = rng.next();
        let key = (BigUint::from(w3) << 192)
            | (BigUint::from(w2) << 128)
            | (BigUint::from(w1) << 64)
            | BigUint::from(w0);
        if exact {
            let key_low = &key & &mt.lo_mask;
            if key_low != mt.lo_target {
                return i;
            }
        } else {
            let key_low = &key & &mt.mask;
            if key_low != mt.target {
                return i;
            }
        }
    }
    targets.len()
}

/// Generate and format the first `count` keys of a PRNG sequence for verbose output,
/// also deriving the secp256k1 public key for any matched index and checking it
/// against the puzzle public key (the ECDSA artifact check).
fn prng_chain_dump(seed: u32, targets: &[MaskedTarget], count: usize, curve_order: &BigUint, exact: bool) -> String {
    let mut rng = MT19937_64::new(seed as u64);
    let mut lines = Vec::with_capacity(count * 2);
    for i in 0..count.min(targets.len()) {
        let mt = &targets[i];
        let w0 = rng.next();
        let w1 = rng.next();
        let w2 = rng.next();
        let w3 = rng.next();
        let key = (BigUint::from(w3) << 192)
            | (BigUint::from(w2) << 128)
            | (BigUint::from(w1) << 64)
            | BigUint::from(w0);
        let (key_low, target_low, matched, candidate_priv) = if exact {
            let low = &key & &mt.lo_mask;
            (low.clone(), mt.lo_target.clone(), low == mt.lo_target, mt.full_target.clone())
        } else {
            let low = &key & &mt.mask;
            (low.clone(), mt.target.clone(), low == mt.target, key.clone())
        };
        lines.push(format!(
            "  [{}] key_low={} target_low={} key={} target={}",
            i,
            hex_low(&key_low, mt.hex_digits),
            hex_low(&target_low, mt.hex_digits),
            hex_full(&key),
            hex_full(&mt.full_target)
        ));
        // ECDSA/secp256k1 artifact check: does the generated/masked key (mod n)
        // produce the puzzle public key?
        if matched {
            let key_mod = &candidate_priv % curve_order;
            if key_mod != BigUint::zero() {
                let bytes = scalar_to_32bytes(&key_mod);
                if let Ok(sk) = SecpSecretKey::from_byte_array(bytes) {
                    let pk = SecpPublicKey::from_secret_key_global(&sk);
                    let pk_bytes = pk.serialize();
                    if let Some(target_pk) = &mt.pubkey {
                        if pk_bytes.as_ref() == target_pk.as_slice() {
                            lines.push(format!("  [MATCH {}] pubkey {} matches puzzle public key", i, hex::encode(&pk_bytes)));
                        }
                    }
                }
            }
        }
    }
    lines.join("\n")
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
    let mode = match args.get(6).map(|s| s.as_str()) {
        Some("hex") => Mode::Hex,
        Some("prng") => Mode::Prng,
        Some("prng_exact") => Mode::PrngExact,
        _ => Mode::Full,
    };
    let report_every: u64 = args
        .get(7)
        .and_then(|s| s.parse().ok())
        .unwrap_or(1_000_000);
    let best_log_path = args.get(8).map(|s| s.as_str()).unwrap_or("profanity_chain_best_seeds.log");
    let score5_log_path = args.get(9).map(|s| s.as_str()).unwrap_or("profanity_chain_score5_seeds.log");

    if threads > 0 {
        rayon::ThreadPoolBuilder::new()
            .num_threads(threads)
            .build_global()
            .unwrap();
    }

    let targets = load_targets(csv_path);
    let pubkeys = load_pubkeys(csv_path);
    let curve_order = BigUint::from_bytes_be(&secp256k1::constants::CURVE_ORDER);
    let masked_targets: Vec<MaskedTarget> = targets
        .iter()
        .zip(pubkeys.iter())
        .map(|((bits, target), pk)| {
            let hex_digits = ((*bits as usize) + 3) / 4;
            let mask = (BigUint::one() << (4 * hex_digits)) - BigUint::one();
            let target_val = target & &mask;
            // puzzle_mask exact: keep lower (bits-1) bits and set bit (bits-1)
            let lo_mask = if *bits >= 1 {
                (BigUint::one() << (*bits as usize - 1)) - BigUint::one()
            } else {
                BigUint::zero()
            };
            let lo_target = target & &lo_mask;
            MaskedTarget {
                mask,
                target: target_val,
                full_target: target.clone(),
                lo_mask,
                lo_target,
                hex_digits,
                pubkey: pk.clone(),
            }
        })
        .collect();

    let mode_str = match mode {
        Mode::Hex => "hex",
        Mode::Full => "full",
        Mode::Prng => "prng",
        Mode::PrngExact => "prng_exact",
    };
    println!("Loaded {} solved puzzle targets (mode={})", targets.len(), mode_str);
    println!("Scanning seeds {:#010x}..{:#010x} (report every {} seeds)", start_seed, end_seed, report_every);

    let checked = AtomicU64::new(0);
    let candidates = AtomicU64::new(0);
    let best: Mutex<(u64, u64)> = Mutex::new((0, 0));
    let best_log = Mutex::new(
        OpenOptions::new()
            .create(true)
            .append(true)
            .open(best_log_path)
            .expect("failed to open best-seed log"),
    );
    let score5_log = Mutex::new(
        OpenOptions::new()
            .create(true)
            .append(true)
            .open(score5_log_path)
            .expect("failed to open score5-seed log"),
    );
    let t0 = Instant::now();

    let max_offset_big = if max_offset > 0 {
        Some(BigUint::from(max_offset))
    } else {
        None
    };

    (start_seed..end_seed).into_par_iter().for_each(|seed| {
        let seed32 = seed as u32;
        let (reached, is_candidate, offset_str) = match mode {
            Mode::Prng => {
                let reached = check_prng_sequence(seed32, &masked_targets, false) as u64;
                if reached == targets.len() as u64 {
                    (reached, true, String::from(" (prng sequence)"))
                } else {
                    (reached, false, String::new())
                }
            }
            Mode::PrngExact => {
                let reached = check_prng_sequence(seed32, &masked_targets, true) as u64;
                if reached == targets.len() as u64 {
                    (reached, true, String::from(" (prng_exact sequence)"))
                } else {
                    (reached, false, String::new())
                }
            }
            _ => {
                let base = profanity_base(seed32);
                match check_chain(&base, &targets, &mode, &masked_targets) {
                    Ok((offset, modulus)) => {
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
                            (targets.len() as u64, true, format!(" offset={}", offset))
                        } else {
                            (targets.len() as u64, false, String::new())
                        }
                    }
                    Err(i) => (i as u64, false, String::new()),
                }
            }
        };

        if is_candidate {
            println!("CANDIDATE seed={:#010x}{}", seed, offset_str);
        }

        // Track the highest chain index reached by any seed so far and dump the chain.
        // Also record every Prng seed that reaches score >= 5 for later analysis.
        let is_new_best = {
            let mut best_lock = best.lock().unwrap();
            if reached > best_lock.0 {
                *best_lock = (reached, seed);
                true
            } else {
                false
            }
        };
        let score_log_threshold: u64 = match mode {
            Mode::PrngExact => 8,
            _ => 5,
        };
        let log_score5 = matches!(mode, Mode::Prng | Mode::PrngExact) && reached >= score_log_threshold;
        if is_new_best || log_score5 {
            let dump_count = if reached < targets.len() as u64 {
                reached as usize + 1
            } else {
                targets.len()
            };
            let dump = match mode {
                Mode::Prng => prng_chain_dump(seed as u32, &masked_targets, dump_count, &curve_order, false),
                Mode::PrngExact => prng_chain_dump(seed as u32, &masked_targets, dump_count, &curve_order, true),
                _ => String::new(),
            };
            let timestamp = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap_or_default()
                .as_secs();
            if is_new_best {
                if !dump.is_empty() {
                    let msg = format!(
                        "[{}] NEW BEST seed={:#010x} reached={}/{}\n{}\n",
                        timestamp, seed, reached, targets.len(), dump
                    );
                    println!("{}", msg.trim_end());
                    let _ = best_log.lock().unwrap().write_all(msg.as_bytes());
                } else {
                    let msg = format!(
                        "[{}] NEW BEST seed={:#010x} reached={}/{}\n",
                        timestamp, seed, reached, targets.len()
                    );
                    print!("{}", msg);
                    let _ = best_log.lock().unwrap().write_all(msg.as_bytes());
                }
            }
            if log_score5 && !dump.is_empty() {
                let msg = format!(
                    "[{}] SCORE5+ seed={:#010x} reached={}/{}\n{}\n",
                    timestamp, seed, reached, targets.len(), dump
                );
                let _ = score5_log.lock().unwrap().write_all(msg.as_bytes());
            }
        }

        let n = checked.fetch_add(1, Ordering::Relaxed) + 1;
        if n % report_every == 0 {
            let elapsed = t0.elapsed().as_secs_f64();
            let rate = n as f64 / elapsed;
            let (best_len, best_seed) = *best.lock().unwrap();
            println!(
                "... checked {}M seeds, candidates={}, best={}/{} @ seed={:#010x}, {:.2} seeds/s",
                n / 1_000_000,
                candidates.load(Ordering::Relaxed),
                best_len,
                targets.len(),
                best_seed,
                rate
            );
        }
    });

    let elapsed = t0.elapsed().as_secs_f64();
    let (best_len, best_seed) = *best.lock().unwrap();
    println!(
        "Done. Checked {} seeds in {:.2}s ({:.2} seeds/s), candidates={}, best={}/{} @ seed={:#010x}",
        checked.load(Ordering::Relaxed),
        elapsed,
        checked.load(Ordering::Relaxed) as f64 / elapsed,
        candidates.load(Ordering::Relaxed),
        best_len,
        targets.len(),
        best_seed,
    );
}
