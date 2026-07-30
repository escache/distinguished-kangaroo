// CUDA scanner for the Profanity weak-seed (2^32) keyspace.
//
// Mirrors the CPU scanner in ../src: MT19937-64 seeded with a 32-bit value
// yields four 64-bit words that become a secp256k1 private key, whose
// P2PKH (compressed + uncompressed) and P2SH-P2WPKH hash160s are matched
// against a sorted packed hash160 index.
//
// With --offset-window N, each base seed is checked at offsets 0..N via
// incremental point addition (+G per step) after the initial scalar multiply.
//
// Only the first four MT outputs are consumed, and after the twist those
// depend on state[0..4] and state[156..159] alone, so the generator is
// unrolled to a 160-step init over eight registers instead of a 312-word
// state plus a full twist.
//
// Build:  nvcc -O3 -arch=sm_120 -o profanity_cuda profanity_cuda.cu

#include "secp256k1_cuda.cuh"

// ------------------------------------------------------------------ mt19937 ----

HD void profanity_words(uint32_t seed, uint64_t words[4]) {
  const uint64_t MULT = 6364136223846793005ULL;
  uint64_t s[5];
  uint64_t t[4];
  uint64_t prev = (uint64_t)seed;
  s[0] = prev;
  for (int i = 1; i <= 159; i++) {
    prev = MULT * (prev ^ (prev >> 62)) + (uint64_t)i;
    if (i <= 4) s[i] = prev;
    if (i >= 156) t[i - 156] = prev;
  }
  for (int i = 0; i < 4; i++) {
    uint64_t x = (s[i] & 0xffffffff80000000ULL) | (s[i + 1] & 0x7fffffffULL);
    uint64_t y = t[i] ^ (x >> 1) ^ ((x & 1) ? 0xb5026f5aa96619e9ULL : 0ULL);
    y ^= (y >> 29) & 0x5555555555555555ULL;
    y ^= (y << 17) & 0x71d67fffeda60000ULL;
    y ^= (y << 37) & 0xfff7eee000000000ULL;
    y ^= y >> 43;
    words[i] = y;
  }
}

// Returns false when the key is zero or >= the group order, matching the CPU scanner.
HD bool profanity_privkey(uint32_t seed, int word_order_low, uint8_t key[32]) {
  uint64_t words[4];
  profanity_words(seed, words);
  for (int i = 0; i < 4; i++) {
    int idx = word_order_low ? (3 - i) : i;
    uint64_t w = words[idx];
    for (int b = 0; b < 8; b++) key[i * 8 + b] = (uint8_t)(w >> (56 - 8 * b));
  }
  return key_in_range(key);
}

// key = key + delta (integer addition), valid only when the result is a usable scalar.
HD bool add_scalar_offset(uint8_t key[32], uint64_t delta) {
  if (delta == 0) return key_in_range(key);
  uint64_t carry = delta;
  for (int i = 31; i >= 0; i--) {
    uint64_t sum = (uint64_t)key[i] + (carry & 0xff);
    key[i] = (uint8_t)sum;
    carry = (carry >> 8) + (sum >> 8);
  }
  if (carry != 0) return false;
  return key_in_range(key);
}

__global__ void profanity_kernel(uint32_t start, uint32_t count, int word_order_low, uint32_t offset_window,
                                 uint32_t variant_mask, const affine *__restrict__ tbl,
                                 const affine *__restrict__ generator, const uint32_t *__restrict__ bloom,
                                 uint64_t bloom_mask, const uint8_t *__restrict__ records,
                                 uint64_t record_count, Hit *hits, uint32_t *hit_count,
                                 uint32_t hit_capacity) {
  uint32_t idx = blockIdx.x * blockDim.x + threadIdx.x;
  if (idx >= count) return;
  uint32_t seed = start + idx;
  uint8_t base_key[32];
  if (!profanity_privkey(seed, word_order_low, base_key)) return;

  jacobian point;
  scalar_mul_g(&point, base_key, tbl);
  uint8_t key[32];
  memcpy(key, base_key, 32);

  for (uint32_t off = 0; off <= offset_window; off++) {
    if (off > 0) {
      j_add_affine(&point, generator);
      if (!add_scalar_offset(key, 1)) break;
    }
    affine pub;
    j_to_affine(&pub, &point);
    uint64_t tag = offset_window ? (((uint64_t)seed << 32) | off) : seed;
    check_pubkey(key, tag, variant_mask, &pub, bloom, bloom_mask, records, record_count, hits, hit_count,
                 hit_capacity);
  }
}

// Reference CPU path, used by --verify to prove the device code agrees.
static void host_derive(uint32_t seed, int low, uint32_t offset, const std::vector<affine> &tbl) {
  uint8_t key[32];
  if (!profanity_privkey(seed, low, key)) {
    printf("seed=%u offset=%u invalid\n", seed, offset);
    return;
  }
  if (!add_scalar_offset(key, offset)) {
    printf("seed=%u offset=%u invalid_after_offset\n", seed, offset);
    return;
  }
  jacobian j;
  scalar_mul_g(&j, key, tbl.data());
  affine p;
  j_to_affine(&p, &j);
  uint8_t xb[32];
  for (int i = 0; i < 4; i++)
    for (int b = 0; b < 8; b++) xb[i * 8 + b] = (uint8_t)(p.x.v[3 - i] >> (56 - 8 * b));
  uint8_t comp[33];
  comp[0] = (p.y.v[0] & 1) ? 0x03 : 0x02;
  memcpy(comp + 1, xb, 32);
  uint8_t h[20];
  hash160(comp, 33, h);
  printf("seed=%u offset=%u word_order=%s privkey_hex=%s p2pkh=%s\n", seed, offset, low ? "low" : "high",
         hex_of(key, 32).c_str(), base58check(0, h).c_str());
}

int main(int argc, char **argv) {
  std::vector<affine> tbl = build_table();
  affine generator = tbl[0];

  int low = 0;
  const char *wo = arg_value(argc, argv, "--word-order");
  if (wo && strcmp(wo, "low") == 0) low = 1;

  if (arg_flag(argc, argv, "--verify")) {
    for (uint32_t s = 0; s < 3; s++) host_derive(s, 0, 0, tbl);
    for (uint32_t s = 0; s < 3; s++) host_derive(s, 1, 0, tbl);
    for (uint32_t s = 0; s < 3; s++) host_derive(s, 0, 1, tbl);
    for (uint32_t s = 0; s < 3; s++) host_derive(s, 1, 1, tbl);
    return 0;
  }

  const char *index_path = arg_value(argc, argv, "--index");
  if (!index_path) {
    fprintf(stderr,
            "usage: profanity_cuda --index PATH [--start N] [--count N] [--word-order high|low]\n"
            "                      [--offset-window N] [--variants comp,uncomp,p2sh] [--out PATH]\n"
            "                      [--block N] [--verify]\n");
    return 1;
  }

  uint64_t start = arg_value(argc, argv, "--start") ? strtoull(arg_value(argc, argv, "--start"), nullptr, 10) : 0;
  uint64_t count =
      arg_value(argc, argv, "--count") ? strtoull(arg_value(argc, argv, "--count"), nullptr, 10) : (1ULL << 32);
  if (start + count > (1ULL << 32)) count = (1ULL << 32) - start;
  uint32_t offset_window =
      arg_value(argc, argv, "--offset-window") ? (uint32_t)strtoull(arg_value(argc, argv, "--offset-window"), nullptr, 10)
                                               : 0u;
  bool packed_tags = offset_window > 0;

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
      arg_value(argc, argv, "--block") ? strtoull(arg_value(argc, argv, "--block"), nullptr, 10) : (1ULL << 24);
  uint32_t reported = 0;
  cudaEvent_t t0, t1;
  cudaEventCreate(&t0);
  cudaEventCreate(&t1);
  cudaEventRecord(t0);

  affine *d_generator = nullptr;
  cuda_check(cudaMalloc(&d_generator, sizeof(affine)), "malloc generator");
  cuda_check(cudaMemcpy(d_generator, &generator, sizeof(affine), cudaMemcpyHostToDevice), "copy generator");

  const uint64_t keys_per_seed = (uint64_t)offset_window + 1;
  for (uint64_t done = 0; done < count; done += chunk) {
    uint32_t n = (uint32_t)std::min<uint64_t>(chunk, count - done);
    uint32_t blocks = (n + threads - 1) / threads;
    profanity_kernel<<<blocks, threads>>>((uint32_t)(start + done), n, low, offset_window, variant_mask, index.d_tbl,
                                          d_generator, index.d_bloom, index.bloom_mask, index.d_records,
                                          index.record_count, index.d_hits, index.d_hit_count, ScanIndex::hit_capacity);
    cuda_check(cudaGetLastError(), "kernel launch");
    cuda_check(cudaDeviceSynchronize(), "kernel sync");
    reported = index.drain(reported, out, "seed", packed_tags);

    float ms = 0;
    cudaEventRecord(t1);
    cudaEventSynchronize(t1);
    cudaEventElapsedTime(&ms, t0, t1);
    uint64_t keys_done = (done + n) * keys_per_seed;
    uint64_t keys_total = count * keys_per_seed;
    fprintf(stderr, "progress seeds=%llu/%llu keys=%llu/%llu rate=%.1f keys/s hits=%u\n",
            (unsigned long long)(done + n), (unsigned long long)count, (unsigned long long)keys_done,
            (unsigned long long)keys_total, (double)keys_done / (ms / 1000.0), reported);
  }

  cudaFree(d_generator);
  if (out) fclose(out);
  index.free_device();
  return 0;
}
