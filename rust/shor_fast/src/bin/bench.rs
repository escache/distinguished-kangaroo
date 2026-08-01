//! Standalone BSGS benchmark (no Python required).

use std::time::Instant;

use num_bigint::BigUint;
use shor_fast::multiplicative_order_bsgs;

fn bench_one(n: u64, a: u64, trials: u32) {
    let n = BigUint::from(n);
    let a = BigUint::from(a);
    let start = Instant::now();
    let mut last = 0u64;
    for _ in 0..trials {
        let r = multiplicative_order_bsgs(&a, &n, None).expect("order");
        let digits = r.to_u64_digits();
        last = if digits.len() == 1 { digits[0] } else { 0 };
    }
    let elapsed = start.elapsed();
    let per_us = elapsed.as_secs_f64() * 1e6 / trials as f64;
    println!(
        "n={} a={} r={} trials={trials:>5}  {per_us:>8.1} µs/trial",
        n, a, last
    );
}

fn main() {
    println!("shor_fast BSGS benchmark (release build)\n");
    bench_one(91, 5, 10_000);
    bench_one(589, 21, 5_000);
    bench_one(8633, 3, 2_000);
    bench_one(1_000_003, 7, 500);
    bench_one(4_294_967_291, 2, 50);
}
