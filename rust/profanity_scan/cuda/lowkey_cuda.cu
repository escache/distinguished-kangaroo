// CUDA scanner for small secp256k1 private keys.
//
// This is the catch-all for truncated entropy: rather than modelling a specific
// broken generator, it enumerates k = 1, 2, 3, ... directly, so it covers every
// RNG whose output collapsed into a low range -- 32-bit seeds cast to scalars,
// timestamps, counters, off-by-one buffer bugs -- in one pass, without knowing
// which generator produced them.
//
// Each scalar is checked as compressed P2PKH, uncompressed P2PKH and
// P2SH-P2WPKH, against the same funded-address index the other scanners use.
//
// Cost note: this derives every key with the fixed-base comb, i.e. ~10^8 keys/s.
// Consecutive scalars admit a much faster incremental form (one point addition
// per step, with a batched modular inversion shared across a warp), which is
// what BitCrack and VanitySearch do; that is worth writing before attempting
// ranges beyond ~2^40, and is not implemented here.
//
// Build:  nvcc -O3 -arch=sm_120 -o lowkey_cuda lowkey_cuda.cu

#include "secp256k1_cuda.cuh"

__global__ void lowkey_kernel(uint64_t start, uint64_t count, uint32_t variant_mask,
                              const affine *__restrict__ tbl, const uint32_t *__restrict__ bloom,
                              uint64_t bloom_mask, const uint8_t *__restrict__ records,
                              uint64_t record_count, Hit *hits, uint32_t *hit_count,
                              uint32_t hit_capacity) {
  uint64_t idx = (uint64_t)blockIdx.x * blockDim.x + threadIdx.x;
  if (idx >= count) return;
  uint64_t k = start + idx;
  if (k == 0) return;  // 0 is not a valid scalar

  uint8_t key[32] = {0};
  for (int b = 0; b < 8; b++) key[31 - b] = (uint8_t)(k >> (8 * b));
  check_key(key, k, variant_mask, tbl, bloom, bloom_mask, records, record_count, hits, hit_count,
            hit_capacity);
}

// k = 1 is G itself, whose addresses are well known; that makes it a usable
// end-to-end check of scalar multiply, hashing and encoding.
static void host_verify(const std::vector<affine> &tbl) {
  static const char *EXPECTED[3] = {"1BgGZ9tcN4rm9KBzDn7KprQz87SZ26SAMH", "1EHNa6Q4Jz2uvNExL497mE43ikXhwF6kZm",
                                    "3JvL6Ymt8MVWiCNHC7oWU6nLeHNJKLZGLN"};
  const char *labels[3] = {"k=1 comp P2PKH", "k=1 uncomp P2PKH", "k=1 P2SH-P2WPKH"};
  uint8_t key[32] = {0};
  key[31] = 1;

  uint8_t comp[33];
  if (!pubkey_compressed(key, tbl.data(), comp)) {
    printf("k=1 is at infinity, which cannot happen\n");
    return;
  }
  jacobian j;
  scalar_mul_g(&j, key, tbl.data());
  affine p;
  j_to_affine(&p, &j);

  uint8_t uncomp[65];
  uncomp[0] = 0x04;
  for (int i = 0; i < 4; i++)
    for (int b = 0; b < 8; b++) {
      uncomp[1 + i * 8 + b] = (uint8_t)(p.x.v[3 - i] >> (56 - 8 * b));
      uncomp[33 + i * 8 + b] = (uint8_t)(p.y.v[3 - i] >> (56 - 8 * b));
    }

  uint8_t h[3][20];
  hash160(comp, 33, h[0]);
  hash160(uncomp, 65, h[1]);
  uint8_t redeem[22] = {0x00, 0x14};
  for (int i = 0; i < 20; i++) redeem[2 + i] = h[0][i];
  hash160(redeem, 22, h[2]);

  for (int i = 0; i < 3; i++) {
    std::string addr = base58check(i == 2 ? 5 : 0, h[i]);
    printf("%-18s %s  %s\n", labels[i], addr.c_str(), addr == EXPECTED[i] ? "OK" : "MISMATCH");
  }
}

int main(int argc, char **argv) {
  std::vector<affine> tbl = build_table();

  if (arg_flag(argc, argv, "--verify")) {
    host_verify(tbl);
    return 0;
  }

  const char *index_path = arg_value(argc, argv, "--index");
  if (!index_path) {
    fprintf(stderr,
            "usage: lowkey_cuda --index PATH [--start N] [--count N]\n"
            "                   [--variants comp,uncomp,p2sh] [--out PATH] [--block N] [--verify]\n");
    return 1;
  }

  uint64_t start = arg_value(argc, argv, "--start") ? strtoull(arg_value(argc, argv, "--start"), nullptr, 0) : 1;
  uint64_t count =
      arg_value(argc, argv, "--count") ? strtoull(arg_value(argc, argv, "--count"), nullptr, 0) : (1ULL << 32);

  uint32_t variant_mask = 7;
  if (const char *v = arg_value(argc, argv, "--variants"))
    if (!parse_variants(v, &variant_mask)) return 1;

  ScanIndex index;
  if (!index.load(index_path, tbl)) return 1;

  FILE *out = nullptr;
  if (const char *p = arg_value(argc, argv, "--out")) {
    out = fopen(p, "a");
    if (!out) {
      fprintf(stderr, "cannot open %s for append\n", p);
      return 1;
    }
  }

  const uint32_t threads = 256;
  uint64_t chunk =
      arg_value(argc, argv, "--block") ? strtoull(arg_value(argc, argv, "--block"), nullptr, 0) : (1ULL << 24);
  uint32_t reported = 0;
  cudaEvent_t t0, t1;
  cudaEventCreate(&t0);
  cudaEventCreate(&t1);
  cudaEventRecord(t0);

  for (uint64_t done = 0; done < count; done += chunk) {
    uint64_t n = std::min<uint64_t>(chunk, count - done);
    uint64_t blocks = (n + threads - 1) / threads;
    lowkey_kernel<<<(uint32_t)blocks, threads>>>(start + done, n, variant_mask, index.d_tbl, index.d_bloom,
                                                 index.bloom_mask, index.d_records, index.record_count,
                                                 index.d_hits, index.d_hit_count, ScanIndex::hit_capacity);
    cuda_check(cudaGetLastError(), "kernel launch");
    cuda_check(cudaDeviceSynchronize(), "kernel sync");
    reported = index.drain(reported, out, "k", false);

    float ms = 0;
    cudaEventRecord(t1);
    cudaEventSynchronize(t1);
    cudaEventElapsedTime(&ms, t0, t1);
    double rate = (double)(done + n) / (ms / 1000.0);
    fprintf(stderr, "progress k=%llu/%llu rate=%.1f keys/s eta=%.2f h hits=%u\n",
            (unsigned long long)(done + n), (unsigned long long)count, rate,
            (double)(count - done - n) / rate / 3600.0, reported);
  }

  if (out) fclose(out);
  index.free_device();
  return 0;
}
