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
// With --target-address and --verbose, tracks the closest compressed-P2PKH
// hash160 prefix match and prints rolling best-match lines on stderr.
//
// Build:  nvcc -O3 -arch=sm_120 -o profanity_cuda profanity_cuda.cu

#include "secp256k1_cuda.cuh"

#include <algorithm>
#include <cstring>
#include <string>
#include <vector>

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
                                 uint64_t record_count, Hit *hits, uint32_t *hit_count, uint32_t hit_capacity,
                                 const uint8_t *target_h160, ClosestMatch *closest) {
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
                 hit_capacity, target_h160, closest);
  }
}

static bool b58decode_p2pkh(const char *addr, uint8_t out[20]) {
  static const char *ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
  std::vector<uint8_t> digits(1, 0);
  for (const char *p = addr; *p; p++) {
    const char *q = strchr(ALPHABET, *p);
    if (!q) return false;
    int carry = (int)(q - ALPHABET);
    for (size_t i = 0; i < digits.size(); i++) {
      carry += (int)digits[i] * 58;
      digits[i] = (uint8_t)(carry & 0xff);
      carry >>= 8;
    }
    while (carry > 0) {
      digits.push_back((uint8_t)(carry & 0xff));
      carry >>= 8;
    }
  }
  int zeros = 0;
  for (const char *p = addr; *p == '1'; p++) zeros++;
  std::vector<uint8_t> body(zeros, 0);
  body.insert(body.end(), digits.rbegin(), digits.rend());
  if (body.size() < 5) return false;
  uint8_t chk[32];
  sha256(body.data(), body.size() - 4, chk);
  sha256(chk, 32, chk);
  if (memcmp(chk, body.data() + body.size() - 4, 4) != 0) return false;
  if (body[0] != 0 || body.size() != 25) return false;
  memcpy(out, body.data() + 1, 20);
  return true;
}

static size_t prefix_chars(const std::string &a, const std::string &b) {
  size_t n = std::min(a.size(), b.size());
  size_t i = 0;
  while (i < n && a[i] == b[i]) i++;
  return i;
}

static void decode_tag(uint64_t tag, bool packed, uint32_t *seed, uint32_t *offset) {
  if (packed) {
    *seed = (uint32_t)(tag >> 32);
    *offset = (uint32_t)(tag & 0xffffffffu);
  } else {
    *seed = (uint32_t)tag;
    *offset = 0;
  }
}

struct VerboseBest {
  uint32_t h160_prefix = 0;
  size_t addr_prefix = 0;
  uint32_t seed = 0;
  uint32_t offset = 0;
  std::string address;
  std::string privkey_hex;
};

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

static bool update_verbose_best(VerboseBest *best, const ClosestMatch &cm, bool packed_tags,
                                const std::string &target_addr) {
  if (cm.h160_prefix == 0) return false;
  uint32_t seed = 0, offset = 0;
  decode_tag(cm.tag, packed_tags, &seed, &offset);
  std::string addr = base58check(0, cm.h160);
  size_t addr_prefix = prefix_chars(addr, target_addr);
  bool improved = cm.h160_prefix > best->h160_prefix ||
                  (cm.h160_prefix == best->h160_prefix && addr_prefix > best->addr_prefix);
  if (!improved) return false;
  best->h160_prefix = cm.h160_prefix;
  best->addr_prefix = addr_prefix;
  best->seed = seed;
  best->offset = offset;
  best->address = addr;
  best->privkey_hex = hex_of(cm.key, 32);
  return true;
}

static void print_verbose_progress(FILE *closest_out, const VerboseBest &best, const std::string &target_addr,
                                   uint64_t seeds_done, uint64_t seeds_total, uint64_t keys_done, uint64_t keys_total,
                                   double keys_per_s, uint32_t hits, const char *word_order) {
  std::string shared = best.address.substr(0, best.addr_prefix);
  fprintf(stderr,
          "progress seeds=%llu/%llu keys=%llu/%llu rate=%.1fM keys/s hits=%u word_order=%s\n",
          (unsigned long long)seeds_done, (unsigned long long)seeds_total, (unsigned long long)keys_done,
          (unsigned long long)keys_total, keys_per_s / 1e6, hits, word_order);
  fprintf(stderr,
          "  closest match: addr_prefix=%zu/%zu h160_prefix=%u/20 shared=\"%s\"\n"
          "                 address=%s seed=%u offset=%u privkey=%s\n",
          best.addr_prefix, target_addr.size(), best.h160_prefix, shared.c_str(), best.address.c_str(), best.seed,
          best.offset, best.privkey_hex.c_str());
  if (closest_out) {
    fprintf(closest_out,
            "{\"addr_prefix\":%zu,\"h160_prefix\":%u,\"target\":\"%s\",\"address\":\"%s\",\"seed\":%u,"
            "\"offset\":%u,\"privkey_hex\":\"%s\",\"seeds_done\":%llu,\"keys_done\":%llu,\"keys_per_s\":%.1f}\n",
            best.addr_prefix, best.h160_prefix, target_addr.c_str(), best.address.c_str(), best.seed, best.offset,
            best.privkey_hex.c_str(), (unsigned long long)seeds_done, (unsigned long long)keys_done, keys_per_s);
    fflush(closest_out);
  }
}

int main(int argc, char **argv) {
  std::vector<affine> tbl = build_table();
  affine generator = tbl[0];

  int low = 0;
  const char *wo = arg_value(argc, argv, "--word-order");
  if (wo && strcmp(wo, "low") == 0) low = 1;
  const char *word_order = low ? "low" : "high";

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
            "                      [--offset-window N] [--target-address ADDR] [--verbose]\n"
            "                      [--closest-out PATH] [--variants comp,uncomp,p2sh] [--out PATH]\n"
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
  bool verbose = arg_flag(argc, argv, "--verbose");
  const char *target_addr = arg_value(argc, argv, "--target-address");
  if (verbose && !target_addr) {
    fprintf(stderr, "--verbose requires --target-address\n");
    return 1;
  }

  uint8_t target_h160[20] = {};
  bool track_closest = false;
  std::string target_str;
  if (target_addr) {
    if (!b58decode_p2pkh(target_addr, target_h160)) {
      fprintf(stderr, "invalid --target-address %s\n", target_addr);
      return 1;
    }
    target_str = target_addr;
    track_closest = true;
    fprintf(stderr, "target %s hash160=%s offset_window=%u word_order=%s verbose=%s\n", target_addr,
            hex_of(target_h160, 20).c_str(), offset_window, word_order, verbose ? "yes" : "no");
  }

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
  FILE *closest_out = nullptr;
  if (const char *p = arg_value(argc, argv, "--closest-out")) {
    closest_out = fopen(p, "a");
    if (!closest_out) {
      fprintf(stderr, "cannot open %s for append\n", p);
      return 1;
    }
  }

  ClosestMatch h_closest = {};
  ClosestMatch *d_closest = nullptr;
  uint8_t *d_target = nullptr;
  if (track_closest) {
    cuda_check(cudaMalloc(&d_closest, sizeof(ClosestMatch)), "malloc closest");
    cuda_check(cudaMemcpy(d_closest, &h_closest, sizeof(ClosestMatch), cudaMemcpyHostToDevice), "copy closest");
    cuda_check(cudaMalloc(&d_target, 20), "malloc target");
    cuda_check(cudaMemcpy(d_target, target_h160, 20, cudaMemcpyHostToDevice), "copy target");
  }

  const uint32_t threads = 256;
  uint64_t default_chunk = (1ULL << 24);
  if (offset_window > 0) default_chunk = (1ULL << 14);
  if (verbose) default_chunk = (1ULL << 12);
  uint64_t chunk =
      arg_value(argc, argv, "--block") ? strtoull(arg_value(argc, argv, "--block"), nullptr, 10) : default_chunk;
  uint32_t reported = 0;
  VerboseBest verbose_best;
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
                                          index.record_count, index.d_hits, index.d_hit_count, ScanIndex::hit_capacity,
                                          d_target, d_closest);
    cuda_check(cudaGetLastError(), "kernel launch");
    cuda_check(cudaDeviceSynchronize(), "kernel sync");
    reported = index.drain(reported, out, "seed", packed_tags);

    float ms = 0;
    cudaEventRecord(t1);
    cudaEventSynchronize(t1);
    cudaEventElapsedTime(&ms, t0, t1);
    uint64_t keys_done = (done + n) * keys_per_seed;
    uint64_t keys_total = count * keys_per_seed;
    double keys_per_s = (double)keys_done / (ms / 1000.0);

    bool best_improved = false;
    if (track_closest) {
      ClosestMatch chunk_best = {};
      cuda_check(cudaMemcpy(&chunk_best, d_closest, sizeof(ClosestMatch), cudaMemcpyDeviceToHost), "copy closest");
      best_improved = update_verbose_best(&verbose_best, chunk_best, packed_tags, target_str);
    }

    if (verbose && verbose_best.h160_prefix > 0) {
      print_verbose_progress(closest_out, verbose_best, target_str, done + n, count, keys_done, keys_total, keys_per_s,
                             reported, word_order);
    } else {
      fprintf(stderr, "progress seeds=%llu/%llu keys=%llu/%llu rate=%.1f keys/s hits=%u\n",
              (unsigned long long)(done + n), (unsigned long long)count, (unsigned long long)keys_done,
              (unsigned long long)keys_total, keys_per_s, reported);
    }
    if (best_improved && !verbose) {
      fprintf(stderr, "  new closest: addr_prefix=%zu/%zu h160_prefix=%u/20 address=%s seed=%u offset=%u\n",
              verbose_best.addr_prefix, target_str.size(), verbose_best.h160_prefix, verbose_best.address.c_str(),
              verbose_best.seed, verbose_best.offset);
    }
  }

  cudaFree(d_generator);
  if (d_closest) cudaFree(d_closest);
  if (d_target) cudaFree(d_target);
  if (out) fclose(out);
  if (closest_out) fclose(closest_out);
  index.free_device();
  return 0;
}
