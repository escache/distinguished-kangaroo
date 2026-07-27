use profanity_scan::{
    add_offset, base58check, derive, derive_with, profanity_privkey, Variant, WordOrder,
};
use secp256k1::Secp256k1;
use std::fs;
use std::io::{self, Write};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::Instant;

struct Bloom {
    bits: Vec<u8>,
    mask: u64,
}
impl Bloom {
    fn new(items: &[[u8; 20]]) -> Self {
        let count = items.len().max(1) as f64;
        let nbits = ((count * 9.6).ceil() as usize).next_power_of_two().max(64);
        let mut b = Self {
            bits: vec![0; nbits / 8],
            mask: nbits as u64 - 1,
        };
        for x in items {
            b.add(x);
        }
        b
    }
    fn hashes(x: &[u8; 20]) -> (u64, u64) {
        let mut a = 0xcbf29ce484222325u64;
        let mut b = 0x9e3779b185ebca87u64;
        for (i, &v) in x.iter().enumerate() {
            a = (a ^ v as u64).wrapping_mul(0x100000001b3);
            b ^= (v as u64)
                .wrapping_add((i as u64) << 8)
                .wrapping_mul(0x9e3779b97f4a7c15);
            b = b.rotate_left(13).wrapping_mul(0xbf58476d1ce4e5b9);
        }
        (a, b | 1)
    }
    fn add(&mut self, x: &[u8; 20]) {
        let (h, step) = Self::hashes(x);
        for i in 0..7 {
            let p = h
                .wrapping_add(step.wrapping_mul(i))
                .wrapping_add(i * i as u64)
                & self.mask;
            self.bits[(p / 8) as usize] |= 1 << (p % 8);
        }
    }
    fn may_contain(&self, x: &[u8; 20]) -> bool {
        let (h, step) = Self::hashes(x);
        (0..7).all(|i| {
            let p = h
                .wrapping_add(step.wrapping_mul(i))
                .wrapping_add(i * i as u64)
                & self.mask;
            self.bits[(p / 8) as usize] & (1 << (p % 8)) != 0
        })
    }
}
struct Index {
    records: Vec<[u8; 20]>,
    bloom: Bloom,
}
impl Index {
    fn load(path: &str) -> io::Result<Self> {
        let bytes = fs::read(path)?;
        if bytes.len() % 20 != 0 {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "loyce index length is not divisible by 20",
            ));
        }
        let records: Vec<[u8; 20]> = bytes
            .chunks_exact(20)
            .map(|c| {
                let mut x = [0; 20];
                x.copy_from_slice(c);
                x
            })
            .collect();
        if records.windows(2).any(|w| w[0] >= w[1]) {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "loyce index is not sorted/deduplicated",
            ));
        }
        let bloom = Bloom::new(&records);
        Ok(Self { records, bloom })
    }
    fn contains(&self, x: &[u8; 20]) -> bool {
        self.bloom.may_contain(x) && self.records.binary_search(x).is_ok()
    }
}

fn parse_u64(args: &[String], name: &str, default: u64) -> u64 {
    args.iter()
        .position(|x| x == name)
        .and_then(|i| args.get(i + 1))
        .and_then(|x| x.parse().ok())
        .unwrap_or(default)
}
fn option(args: &[String], name: &str) -> Option<String> {
    args.iter()
        .position(|x| x == name)
        .and_then(|i| args.get(i + 1))
        .cloned()
}
fn word_order(args: &[String]) -> WordOrder {
    match option(args, "--word-order").as_deref() {
        Some("low") | Some("w0low") => WordOrder::W0Low,
        _ => WordOrder::W0High,
    }
}
fn variants(args: &[String]) -> Vec<Variant> {
    option(args, "--variants")
        .unwrap_or_else(|| "comp,uncomp,p2sh".into())
        .split(',')
        .filter_map(|x| match x {
            "comp" => Some(Variant::Comp),
            "uncomp" => Some(Variant::Uncomp),
            "p2sh" => Some(Variant::P2sh),
            _ => None,
        })
        .collect()
}
fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}
fn usage() {
    eprintln!("profanity_scan [verify|bench] [--start N --count N --loyce PATH --variants comp,uncomp,p2sh --word-order high|low --threads N --out PATH --checkpoint PATH --resume --offset-window N]");
}

fn verify(_order: WordOrder) {
    let mut mt = profanity_scan::Mt19937_64::new(5489);
    let mut x = 0;
    for _ in 0..10_000 {
        x = mt.next_u64();
    }
    println!("mt_10000={x}");
    for (label, order) in [("high", WordOrder::W0High), ("low", WordOrder::W0Low)] {
        for seed in 0..3u32 {
            match profanity_privkey(seed, order) {
                Some(k) => {
                    let d = derive(&k).unwrap();
                    println!(
                        "seed={seed} word_order={label} privkey_hex={} p2pkh={}",
                        hex(&k),
                        base58check(0, &d.comp)
                    );
                }
                None => println!("seed={seed} word_order={label} invalid"),
            }
        }
    }
}
fn bench(n: u64, order: WordOrder) {
    let start = Instant::now();
    let mut done = 0u64;
    let mut sink = 0u8;
    let secp = Secp256k1::signing_only();
    for seed in 0..n {
        if let Some(k) = profanity_privkey(seed as u32, order) {
            if let Some(d) = derive_with(&secp, &k) {
                sink ^= d.comp[0];
                done += 1;
            }
        }
    }
    let secs = start.elapsed().as_secs_f64();
    println!(
        "bench_keys={done} elapsed_s={secs:.3} keys_per_s={:.2} sink={sink}",
        done as f64 / secs.max(0.000001)
    );
}
fn scan(args: &[String]) -> io::Result<()> {
    let loyce = option(args, "--loyce")
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "--loyce is required"))?;
    let index = Arc::new(Index::load(&loyce)?);
    let checkpoint = option(args, "--checkpoint");
    let mut start = parse_u64(args, "--start", 0);
    let mut count = parse_u64(args, "--count", 1u64 << 32);
    let window = parse_u64(args, "--offset-window", 0);
    if args.iter().any(|x| x == "--resume") {
        let path = checkpoint.as_ref().ok_or_else(|| {
            io::Error::new(
                io::ErrorKind::InvalidInput,
                "--resume requires --checkpoint",
            )
        })?;
        let last = fs::read_to_string(path)?
            .trim()
            .parse::<u64>()
            .map_err(|_| io::Error::new(io::ErrorKind::InvalidData, "invalid checkpoint"))?;
        start = last.saturating_add(1);
        let remaining = (1u64 << 32).saturating_sub(start);
        if !args.iter().any(|x| x == "--count") {
            count = remaining;
        }
    }
    let threads = parse_u64(
        args,
        "--threads",
        thread::available_parallelism()
            .map(|x| x.get() as u64)
            .unwrap_or(1),
    )
    .max(1) as usize;
    let order = word_order(args);
    let wanted = variants(args);
    let out = option(args, "--out");
    let append_output = args.iter().any(|x| x == "--resume")
        || checkpoint
            .as_ref()
            .map(|path| std::path::Path::new(path).exists())
            .unwrap_or(false);
    let writer = if let Some(p) = out {
        let mut options = fs::OpenOptions::new();
        options.create(true);
        if append_output {
            options.append(true);
        } else {
            options.write(true).truncate(true);
        }
        Some(Arc::new(Mutex::new(options.open(p)?)))
    } else {
        None
    };
    let total = (count as u128) * (window as u128 + 1);
    let completed = Arc::new(std::sync::atomic::AtomicU64::new(0));
    let begin = Instant::now();
    let mut handles = Vec::new();
    for t in 0..threads {
        let idx = index.clone();
        let w = writer.clone();
        let done = completed.clone();
        let vs = wanted.clone();
        let cp = checkpoint.clone();
        let lo = (count as u128 * t as u128 / threads as u128) as u64;
        let hi = (count as u128 * (t + 1) as u128 / threads as u128) as u64;
        handles.push(thread::spawn(move || {
            let secp = Secp256k1::signing_only();
            for j in lo..hi {
                let seed128 = start as u128 + j as u128;
                if seed128 >= (1u128 << 32) {
                    break;
                }
                let seed = seed128 as u32;
                if let Some(base) = profanity_privkey(seed, order) {
                    for off in 0..=window {
                        if let Some(key) = add_offset(base, off) {
                            if let Some(d) = derive_with(&secp, &key) {
                                for v in &vs {
                                    let (h, ver, label) = match v {
                                        Variant::Comp => (d.comp, 0, "comp"),
                                        Variant::Uncomp => (d.uncomp, 0, "uncomp"),
                                        Variant::P2sh => (d.p2sh, 5, "p2sh"),
                                    };
                                    if idx.contains(&h) {
                                        let line = format!(
                                            "{{\"seed\":{},\"offset\":{},\"privkey_hex\":\"{}\",\"variant\":\"{}\",\"hash160_hex\":\"{}\",\"address\":\"{}\"}}\n",
                                            seed,
                                            off,
                                            hex(&key),
                                            label,
                                            hex(&h),
                                            base58check(ver, &h)
                                        );
                                        if let Some(out) = &w {
                                            let mut f = out.lock().unwrap();
                                            let _ = f.write_all(line.as_bytes());
                                        } else {
                                            print!("{line}");
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                let n = done.fetch_add(window + 1, std::sync::atomic::Ordering::Relaxed)
                    + window
                    + 1;
                if n % 1_000_000 < window + 1 {
                    let rate = n as f64 / begin.elapsed().as_secs_f64().max(0.000001);
                    eprintln!("progress keys={} rate={:.1} keys/s", n, rate);
                }
                // Worker zero covers the lowest contiguous range.
                if t == 0 && (j + 1) % 1_000_000 == 0 {
                    if let Some(path) = &cp { let _ = fs::write(path, format!("{}", seed)); }
                }
            }
        }));
    }
    for h in handles {
        h.join()
            .map_err(|_| io::Error::new(io::ErrorKind::Other, "worker panicked"))?;
    }
    eprintln!(
        "completed {} keys in {:.3}s ({:.1} keys/s; planned {})",
        completed.load(std::sync::atomic::Ordering::Relaxed),
        begin.elapsed().as_secs_f64(),
        completed.load(std::sync::atomic::Ordering::Relaxed) as f64 / begin.elapsed().as_secs_f64(),
        total
    );
    if let Some(cp) = checkpoint {
        fs::write(
            cp,
            format!("{}", start.saturating_add(count).saturating_sub(1)),
        )?;
    }
    Ok(())
}
fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.first().map(|x| x == "verify").unwrap_or(false) {
        verify(word_order(&args));
        return;
    }
    if args.first().map(|x| x == "bench").unwrap_or(false) {
        bench(parse_u64(&args, "--count", 1_000_000), word_order(&args));
        return;
    }
    if let Err(e) = scan(&args) {
        usage();
        eprintln!("error: {e}");
        std::process::exit(2);
    }
}
