use csv::Reader;
use num_bigint::BigUint;
use num_traits::{One, Zero};
use rayon::prelude::*;
use secp256k1::{PublicKey as SecpPublicKey, SecretKey as SecpSecretKey};
use sha2::{Digest, Sha256};
use std::collections::HashMap;
use std::fs::OpenOptions;
use std::io::Write;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Mutex;
use std::time::Instant;

const CURVE_ORDER: &str = "FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141";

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

fn profanity_key(seed: u32) -> BigUint {
    let mut rng = MT19937_64::new(seed as u64);
    let w0 = BigUint::from(rng.next());
    let w1 = BigUint::from(rng.next());
    let w2 = BigUint::from(rng.next());
    let w3 = BigUint::from(rng.next());
    (w3 << 192) | (w2 << 128) | (w1 << 64) | w0
}

fn puzzle_mask(key: &BigUint, bits: usize) -> BigUint {
    if bits == 0 {
        return BigUint::zero();
    }
    let lo_mask = if bits >= 1 {
        (BigUint::one() << (bits - 1)) - BigUint::one()
    } else {
        BigUint::zero()
    };
    (BigUint::one() << (bits - 1)) | (key & lo_mask)
}

fn scalar_to_32bytes(n: &BigUint) -> [u8; 32] {
    let mut out = [0u8; 32];
    let bytes = n.to_bytes_be();
    let len = bytes.len().min(32);
    out[32 - len..].copy_from_slice(&bytes[bytes.len() - len..]);
    out
}

fn hash160(data: &[u8]) -> [u8; 20] {
    let h1 = Sha256::digest(data);
    let mut r = ripemd::Ripemd160::new();
    r.update(&h1);
    let res = r.finalize();
    res.into()
}

#[derive(Debug, Clone)]
struct Target {
    bits: usize,
    address: String,
    hash160: [u8; 20],
    pubkey: Option<Vec<u8>>,
    btc_value: f64,
    solved: bool,
}

fn load_targets(path: &str) -> Vec<Target> {
    let file = std::fs::File::open(path).expect("failed to open CSV");
    let mut rdr = Reader::from_reader(file);
    let mut out = Vec::new();
    for result in rdr.records() {
        let rec = result.expect("bad CSV row");
        let bits: usize = rec[0].parse().expect("bits parse");
        let address = rec[3].to_string();
        let h160_hex = rec.get(5).unwrap_or("").trim();
        let mut hash160 = [0u8; 20];
        if h160_hex.len() == 40 {
            hash160.copy_from_slice(&hex::decode(h160_hex).expect("hash160 hex decode"));
        }
        let pubkey_hex = rec.get(6).unwrap_or("").trim();
        let pubkey = if pubkey_hex.is_empty() {
            None
        } else {
            hex::decode(pubkey_hex).ok()
        };
        let btc_value: f64 = rec[4].parse().unwrap_or(0.0);
        let solved = !rec.get(7).unwrap_or("").trim().is_empty();
        out.push(Target {
            bits,
            address,
            hash160,
            pubkey,
            btc_value,
            solved,
        });
    }
    out
}

fn parse_seeds_from_log(path: &str) -> Vec<u32> {
    let text = std::fs::read_to_string(path).expect("failed to read seed log");
    let mut seeds = Vec::new();
    for line in text.lines() {
        if let Some(pos) = line.find("seed=0x") {
            let start = pos + 7;
            let end = line[start..]
                .find(|c: char| !c.is_ascii_hexdigit())
                .map(|i| start + i)
                .unwrap_or(line.len());
            let hex = &line[start..end];
            if let Ok(v) = u32::from_str_radix(hex, 16) {
                seeds.push(v);
            }
        }
    }
    seeds.sort_unstable();
    seeds.dedup();
    seeds
}

fn check_seed(seed: u32, targets: &[(usize, [u8; 20])], curve_order: &BigUint) -> Vec<(usize, [u8; 20], String)> {
    let mut rng = MT19937_64::new(seed as u64);
    let mut hits = Vec::new();
    for (i, (bits, target_h160)) in targets.iter().enumerate() {
        let w0 = rng.next();
        let w1 = rng.next();
        let w2 = rng.next();
        let w3 = rng.next();
        let key = (BigUint::from(w3) << 192)
            | (BigUint::from(w2) << 128)
            | (BigUint::from(w1) << 64)
            | BigUint::from(w0);
        let k = puzzle_mask(&key, *bits);
        if k.is_zero() || &k >= curve_order {
            continue;
        }
        let bytes = scalar_to_32bytes(&k);
        if let Ok(sk) = SecpSecretKey::from_slice(&bytes) {
            let pk = SecpPublicKey::from_secret_key_global(&sk);
            let h160 = hash160(&pk.serialize());
            if h160 == *target_h160 {
                hits.push((i, h160, format!("{:#010x}", seed)));
            }
        }
    }
    hits
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let csv_path = args.get(1).map(|s| s.as_str()).unwrap_or("data/puzzle_targets.csv");
    let cmd = args.get(2).map(|s| s.as_str()).unwrap_or("file");
    let seeds_arg = args.get(3).map(|s| s.as_str()).unwrap_or("/tmp/prng_exact_score.log");

    let all_targets = load_targets(csv_path);
    let max_bits = all_targets.iter().map(|t| t.bits).max().unwrap_or(0);
    let target_map: HashMap<[u8; 20], Target> = all_targets
        .iter()
        .map(|t| (t.hash160, t.clone()))
        .collect();
    let target_list: Vec<(usize, [u8; 20])> = all_targets.iter().map(|t| (t.bits, t.hash160)).collect();

    let curve_order = BigUint::parse_bytes(CURVE_ORDER.as_bytes(), 16).unwrap();

    let out_path = "/tmp/addr_check_hits.log";
    let out_file = Mutex::new(
        OpenOptions::new()
            .create(true)
            .append(true)
            .open(out_path)
            .expect("failed to open hit log"),
    );

    let seeds: Vec<u32> = if cmd == "range" {
        let parts: Vec<&str> = seeds_arg.split("..").collect();
        if parts.len() != 2 {
            eprintln!("range format: start..end");
            std::process::exit(1);
        }
        let start: u32 = parts[0].parse().expect("start parse");
        let end: u32 = parts[1].parse().expect("end parse");
        (start..end).collect()
    } else {
        parse_seeds_from_log(seeds_arg)
    };

    println!(
        "Loaded {} targets (max bits={}), {} seeds",
        all_targets.len(),
        max_bits,
        seeds.len()
    );

    let checked = AtomicU64::new(0);
    let hits = AtomicU64::new(0);
    let t0 = Instant::now();

    seeds.into_par_iter().for_each(|seed| {
        let local_hits = check_seed(seed, &target_list, &curve_order);
        if !local_hits.is_empty() {
            let n = hits.fetch_add(local_hits.len() as u64, Ordering::Relaxed);
            let mut file = out_file.lock().unwrap();
            for (idx, _h160, seed_str) in local_hits {
                let t = &target_map[&_h160];
                let line = format!(
                    "seed={} index={} bits={} address={} btc={} solved={}\n",
                    seed_str, idx, t.bits, t.address, t.btc_value, t.solved
                );
                let _ = file.write_all(line.as_bytes());
                println!("HIT {}", line.trim());
            }
        }
        let n = checked.fetch_add(1, Ordering::Relaxed) + 1;
        if n % 1000 == 0 {
            let elapsed = t0.elapsed().as_secs_f64();
            println!("... checked {} seeds, hits={}, {:.2} seeds/s", n, hits.load(Ordering::Relaxed), n as f64 / elapsed);
        }
    });

    let elapsed = t0.elapsed().as_secs_f64();
    println!(
        "Done. Checked {} seeds in {:.2}s ({:.2} seeds/s), hits={}",
        checked.load(Ordering::Relaxed),
        elapsed,
        checked.load(Ordering::Relaxed) as f64 / elapsed,
        hits.load(Ordering::Relaxed)
    );
}
