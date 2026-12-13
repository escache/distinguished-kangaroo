// CUDA scanner for the weak-entropy key generation families.
//
// Same pipeline as rust/profanity_scan/cuda/profanity_cuda.cu — seed -> 32 key
// bytes -> k*G -> hash160 -> sorted-index lookup behind a Bloom filter — with
// the Profanity MT19937-64 shortcut replaced by a family dispatch over the
// ports in weak_entropy_keystreams.cuh.
//
// Every family is checked against the Python model in weak_entropy_families.py
// before it is swept:
//
//   nvcc -O3 -arch=sm_120 -o weak_entropy_cuda cuda/weak_entropy_cuda.cu
//   ./weak_entropy_cuda --self-test
//   python3 cuda/validate_keystreams.py --cmd "./weak_entropy_cuda --dump-keys \
//       --family {family} --start {start} --count {count}"
//   ./weak_entropy_cuda --family php_mt_rand_legacy --count 4294967296 \
//       --index loyce.idx --out hits.jsonl
//
// Read-only research: a hit names a compromised address, nothing more.

#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "weak_entropy_keystreams.cuh"

static void cuda_check(cudaError_t err, const char *what) {
  if (err != cudaSuccess) {
    fprintf(stderr, "cuda error: %s: %s\n", what, cudaGetErrorString(err));
    exit(1);
  }
}

struct Hit {
  int64_t seed;
  uint32_t variant;  // 0 comp (P2PKH/P2WPKH), 1 uncompressed P2PKH, 2 P2SH-P2WPKH
  uint8_t key[32];
  uint8_t h160[20];
};

__global__ void dump_kernel(int family, int64_t start, int64_t stride, uint32_t count, uint8_t *out,
                            uint8_t *ok) {
  uint32_t idx = blockIdx.x * blockDim.x + threadIdx.x;
  if (idx >= count) return;
  uint8_t key[32];
  ok[idx] = family_keystream(family, start + (int64_t)idx * stride, key) ? 1 : 0;
  for (int i = 0; i < 32; i++) out[idx * 32 + i] = ok[idx] ? key[i] : 0;
}

__global__ void scan_kernel(int family, int64_t start, int64_t stride, uint32_t count,
                            uint32_t variant_mask, const affine *__restrict__ tbl,
                            const uint32_t *__restrict__ bloom, uint64_t bloom_mask,
                            const uint8_t *__restrict__ records, uint64_t record_count, Hit *hits,
                            uint32_t *hit_count, uint32_t hit_capacity, uint32_t *rejected) {
  uint32_t idx = blockIdx.x * blockDim.x + threadIdx.x;
  if (idx >= count) return;
  int64_t seed = start + (int64_t)idx * stride;

  uint8_t key[32];
  if (!family_keystream(family, seed, key) || !key_in_range(key)) {
    atomicAdd(rejected, 1u);
    return;
  }

  uint8_t comp_h[20], uncomp_h[20], p2sh_h[20];
  key_hash160s(key, tbl, comp_h, uncomp_h, p2sh_h, variant_mask);

  const uint8_t *candidates[3] = {comp_h, uncomp_h, p2sh_h};
  for (uint32_t variant = 0; variant < 3; variant++) {
    if (!(variant_mask & (1u << variant))) continue;
    const uint8_t *h = candidates[variant];
    if (!bloom_probe(bloom, bloom_mask, h)) continue;
    if (!index_contains(records, record_count, h)) continue;
    uint32_t slot = atomicAdd(hit_count, 1u);
    if (slot >= hit_capacity) continue;
    hits[slot].seed = seed;
    hits[slot].variant = variant;
    for (int i = 0; i < 32; i++) hits[slot].key[i] = key[i];
    for (int i = 0; i < 20; i++) hits[slot].h160[i] = h[i];
  }
}

// -------------------------------------------------------------------- host ----

static const char *arg_value(int argc, char **argv, const char *name) {
  for (int i = 1; i + 1 < argc; i++)
    if (strcmp(argv[i], name) == 0) return argv[i + 1];
  return nullptr;
}

static bool arg_flag(int argc, char **argv, const char *name) {
  for (int i = 1; i < argc; i++)
    if (strcmp(argv[i], name) == 0) return true;
  return false;
}

static int64_t arg_int(int argc, char **argv, const char *name, int64_t fallback) {
  const char *value = arg_value(argc, argv, name);
  return value ? strtoll(value, nullptr, 10) : fallback;
}

// Device keystreams for a seed range, printed as "<seed> <hex>".
static void dump_keys(int family, int64_t start, int64_t stride, uint32_t count) {
  uint8_t *d_out = nullptr, *d_ok = nullptr;
  cuda_check(cudaMalloc(&d_out, (size_t)count * 32), "malloc dump");
  cuda_check(cudaMalloc(&d_ok, count), "malloc dump ok");
  dump_kernel<<<(count + 255) / 256, 256>>>(family, start, stride, count, d_out, d_ok);
  cuda_check(cudaGetLastError(), "dump launch");
  cuda_check(cudaDeviceSynchronize(), "dump sync");
  std::vector<uint8_t> out((size_t)count * 32), ok(count);
  cuda_check(cudaMemcpy(out.data(), d_out, out.size(), cudaMemcpyDeviceToHost), "copy dump");
  cuda_check(cudaMemcpy(ok.data(), d_ok, ok.size(), cudaMemcpyDeviceToHost), "copy dump ok");
  for (uint32_t i = 0; i < count; i++) {
    int64_t seed = start + (int64_t)i * stride;
    if (!ok[i])
      printf("%" PRId64 " -\n", seed);
    else
      printf("%" PRId64 " %s\n", seed, hex_of(out.data() + (size_t)i * 32, 32).c_str());
  }
  cudaFree(d_out);
  cudaFree(d_ok);
}

// Device keystreams vs the same code compiled for the host, every family.
static int self_test() {
  const uint32_t count = 512;
  int failures = 0;
  for (int family = 0; family < FAM_COUNT; family++) {
    const int64_t starts[3] = {0, 1690000000, 1300000000000LL};
    for (int w = 0; w < 3; w++) {
      uint8_t *d_out = nullptr, *d_ok = nullptr;
      cuda_check(cudaMalloc(&d_out, (size_t)count * 32), "malloc self-test");
      cuda_check(cudaMalloc(&d_ok, count), "malloc self-test ok");
      dump_kernel<<<(count + 255) / 256, 256>>>(family, starts[w], 1, count, d_out, d_ok);
      cuda_check(cudaDeviceSynchronize(), "self-test sync");
      std::vector<uint8_t> got((size_t)count * 32), ok(count);
      cuda_check(cudaMemcpy(got.data(), d_out, got.size(), cudaMemcpyDeviceToHost), "copy self-test");
      cuda_check(cudaMemcpy(ok.data(), d_ok, ok.size(), cudaMemcpyDeviceToHost), "copy self-test ok");
      cudaFree(d_out);
      cudaFree(d_ok);
      for (uint32_t i = 0; i < count; i++) {
        uint8_t want[32];
        bool want_ok = family_keystream(family, starts[w] + i, want);
        if (want_ok != (ok[i] != 0) || (want_ok && memcmp(want, got.data() + (size_t)i * 32, 32))) {
          printf("MISMATCH %s seed=%" PRId64 " host=%s device=%s\n", FAMILY_NAMES[family],
                 starts[w] + i, hex_of(want, 32).c_str(),
                 hex_of(got.data() + (size_t)i * 32, 32).c_str());
          failures++;
        }
      }
    }
    printf("%-24s %u seeds x 3 windows  %s\n", FAMILY_NAMES[family], count,
           failures ? "FAILED" : "device == host");
  }
  printf(failures ? "%d mismatches\n" : "all families agree (%d mismatches)\n", failures);
  return failures ? 1 : 0;
}

// Private key and all three address forms for a seed, on the host.
static void verify_seed(int family, int64_t seed, const std::vector<affine> &tbl) {
  uint8_t key[32];
  if (!family_keystream(family, seed, key) || !key_in_range(key)) {
    printf("family=%s seed=%" PRId64 " rejected\n", FAMILY_NAMES[family], seed);
    return;
  }
  uint8_t comp_h[20], uncomp_h[20], p2sh_h[20];
  key_hash160s(key, tbl.data(), comp_h, uncomp_h, p2sh_h, 7);
  printf("family=%s seed=%" PRId64 " privkey=%s p2pkh=%s p2pkh_uncompressed=%s p2sh_p2wpkh=%s p2wpkh=%s\n",
         FAMILY_NAMES[family], seed, hex_of(key, 32).c_str(), base58check(0, comp_h).c_str(),
         base58check(0, uncomp_h).c_str(), base58check(5, p2sh_h).c_str(),
         bech32_p2wpkh(comp_h).c_str());
}

int main(int argc, char **argv) {
  if (arg_flag(argc, argv, "--list")) {
    for (int i = 0; i < FAM_COUNT; i++) printf("%s\n", FAMILY_NAMES[i]);
    return 0;
  }
  if (arg_flag(argc, argv, "--self-test")) return self_test();

  const char *family_name = arg_value(argc, argv, "--family");
  if (!family_name) {
    fprintf(stderr,
            "usage: weak_entropy_cuda --family NAME --index PATH [--start N] [--count N]\n"
            "                         [--stride N] [--variants comp,uncomp,p2sh] [--out PATH]\n"
            "                         [--block N] [--label TEXT]\n"
            "       weak_entropy_cuda --list | --self-test\n"
            "       weak_entropy_cuda --family NAME --dump-keys [--start N] [--count N]\n"
            "       weak_entropy_cuda --family NAME --verify [--start N] [--count N]\n");
    return 1;
  }
  int family = family_by_name(family_name);
  if (family < 0) {
    fprintf(stderr, "unknown family: %s\n", family_name);
    return 1;
  }

  int64_t start = arg_int(argc, argv, "--start", 0);
  int64_t stride = arg_int(argc, argv, "--stride", 1);
  int64_t count = arg_int(argc, argv, "--count", 1LL << 32);
  if (count <= 0) {
    fprintf(stderr, "--count must be positive\n");
    return 1;
  }

  if (arg_flag(argc, argv, "--dump-keys")) {
    dump_keys(family, start, stride, (uint32_t)count);
    return 0;
  }

  std::vector<affine> tbl = build_table();

  if (arg_flag(argc, argv, "--verify")) {
    for (int64_t i = 0; i < count; i++) verify_seed(family, start + i * stride, tbl);
    return 0;
  }

  uint32_t variant_mask = 7;
  if (const char *v = arg_value(argc, argv, "--variants")) {
    variant_mask = 0;
    std::string spec(v);
    size_t pos = 0;
    while (pos <= spec.size()) {
      size_t comma = spec.find(',', pos);
      std::string token = spec.substr(pos, comma == std::string::npos ? std::string::npos : comma - pos);
      if (token == "comp") variant_mask |= 1;
      else if (token == "uncomp") variant_mask |= 2;
      else if (token == "p2sh") variant_mask |= 4;
      else if (!token.empty()) {
        fprintf(stderr, "unknown variant '%s'\n", token.c_str());
        return 1;
      }
      if (comma == std::string::npos) break;
      pos = comma + 1;
    }
    if (!variant_mask) {
      fprintf(stderr, "--variants selected nothing\n");
      return 1;
    }
  }

  const char *index_path = arg_value(argc, argv, "--index");
  if (!index_path) {
    fprintf(stderr, "--index is required for a sweep\n");
    return 1;
  }
  FILE *f = fopen(index_path, "rb");
  if (!f) {
    fprintf(stderr, "cannot open %s\n", index_path);
    return 1;
  }
  fseeko(f, 0, SEEK_END);
  off_t bytes = ftello(f);
  fseeko(f, 0, SEEK_SET);
  if (bytes % 20 != 0) {
    fprintf(stderr, "index size not divisible by 20\n");
    return 1;
  }
  uint64_t record_count = (uint64_t)bytes / 20;
  std::vector<uint8_t> records((size_t)bytes);
  if (fread(records.data(), 1, (size_t)bytes, f) != (size_t)bytes) {
    fprintf(stderr, "short read on index\n");
    return 1;
  }
  fclose(f);
  fprintf(stderr, "index: %llu hash160 records\n", (unsigned long long)record_count);

  // Bloom sized for a false-positive rate around 1e-6 at k=4.
  uint64_t bloom_bits = 1;
  while (bloom_bits < record_count * 32) bloom_bits <<= 1;
  uint64_t bloom_mask = bloom_bits - 1;
  std::vector<uint32_t> bloom((size_t)(bloom_bits / 32), 0u);
  for (uint64_t i = 0; i < record_count; i++) {
    const uint8_t *h = records.data() + i * 20;
    uint64_t a = 0, b = 0;
    for (int k = 0; k < 8; k++) a |= (uint64_t)h[k] << (8 * k);
    for (int k = 0; k < 8; k++) b |= (uint64_t)h[k + 8] << (8 * k);
    b |= 1;
    for (int k = 0; k < 4; k++) {
      uint64_t bit = (a + b * (uint64_t)k) & bloom_mask;
      bloom[bit >> 5] |= 1u << (bit & 31);
    }
  }
  fprintf(stderr, "bloom: %llu bits (%llu MiB)\n", (unsigned long long)bloom_bits,
          (unsigned long long)(bloom_bits / 8 / 1024 / 1024));

  affine *d_tbl = nullptr;
  uint32_t *d_bloom = nullptr;
  uint8_t *d_records = nullptr;
  Hit *d_hits = nullptr;
  uint32_t *d_hit_count = nullptr;
  uint32_t *d_rejected = nullptr;
  const uint32_t hit_capacity = 4096;

  cuda_check(cudaMalloc(&d_tbl, tbl.size() * sizeof(affine)), "malloc tbl");
  cuda_check(cudaMemcpy(d_tbl, tbl.data(), tbl.size() * sizeof(affine), cudaMemcpyHostToDevice), "copy tbl");
  cuda_check(cudaMalloc(&d_bloom, bloom.size() * sizeof(uint32_t)), "malloc bloom");
  cuda_check(cudaMemcpy(d_bloom, bloom.data(), bloom.size() * sizeof(uint32_t), cudaMemcpyHostToDevice),
             "copy bloom");
  cuda_check(cudaMalloc(&d_records, records.size()), "malloc records");
  cuda_check(cudaMemcpy(d_records, records.data(), records.size(), cudaMemcpyHostToDevice), "copy records");
  cuda_check(cudaMalloc(&d_hits, hit_capacity * sizeof(Hit)), "malloc hits");
  cuda_check(cudaMalloc(&d_hit_count, sizeof(uint32_t)), "malloc hit count");
  cuda_check(cudaMemset(d_hit_count, 0, sizeof(uint32_t)), "memset hit count");
  cuda_check(cudaMalloc(&d_rejected, sizeof(uint32_t)), "malloc rejected");
  cuda_check(cudaMemset(d_rejected, 0, sizeof(uint32_t)), "memset rejected");

  FILE *out = nullptr;
  if (const char *p = arg_value(argc, argv, "--out")) {
    out = fopen(p, "a");
    if (!out) {
      fprintf(stderr, "cannot open %s for append\n", p);
      return 1;
    }
  }
  const char *label = arg_value(argc, argv, "--label");

  const uint32_t threads = 256;
  uint64_t chunk = (uint64_t)arg_int(argc, argv, "--block", 1LL << 24);
  uint32_t reported = 0;
  cudaEvent_t t0, t1;
  cudaEventCreate(&t0);
  cudaEventCreate(&t1);
  cudaEventRecord(t0);
  float ms = 0;

  for (int64_t done = 0; done < count; done += (int64_t)chunk) {
    uint32_t n = (uint32_t)std::min<int64_t>((int64_t)chunk, count - done);
    uint32_t blocks = (n + threads - 1) / threads;
    scan_kernel<<<blocks, threads>>>(family, start + done * stride, stride, n, variant_mask, d_tbl, d_bloom,
                                     bloom_mask, d_records, record_count, d_hits, d_hit_count, hit_capacity,
                                     d_rejected);
    cuda_check(cudaGetLastError(), "kernel launch");
    cuda_check(cudaDeviceSynchronize(), "kernel sync");

    uint32_t total = 0;
    cuda_check(cudaMemcpy(&total, d_hit_count, sizeof(uint32_t), cudaMemcpyDeviceToHost), "copy hit count");
    if (total > reported) {
      uint32_t have = std::min(total, hit_capacity);
      std::vector<Hit> hits(have);
      cuda_check(cudaMemcpy(hits.data(), d_hits, have * sizeof(Hit), cudaMemcpyDeviceToHost), "copy hits");
      for (uint32_t i = reported; i < have; i++) {
        const Hit &h = hits[i];
        const char *type = h.variant == 0 ? "p2pkh_or_p2wpkh"
                                          : (h.variant == 1 ? "p2pkh_uncompressed" : "p2sh_p2wpkh");
        std::string address = h.variant == 2 ? base58check(5, h.h160) : base58check(0, h.h160);
        std::string extra = h.variant == 0 ? ",\"p2wpkh_address\":\"" + bech32_p2wpkh(h.h160) + "\"" : "";
        std::string line = "{\"family\":\"" + std::string(FAMILY_NAMES[family]) + "\",\"label\":\"" +
                           std::string(label ? label : "") + "\",\"seed\":" + std::to_string(h.seed) +
                           ",\"privkey_hex\":\"" + hex_of(h.key, 32) + "\",\"addr_type\":\"" + type +
                           "\",\"hash160_hex\":\"" + hex_of(h.h160, 20) + "\",\"address\":\"" + address +
                           "\"" + extra + "}\n";
        if (out)
          fputs(line.c_str(), out);
        else
          fputs(line.c_str(), stdout);
      }
      if (out) fflush(out);
      reported = have;
    }

    cudaEventRecord(t1);
    cudaEventSynchronize(t1);
    cudaEventElapsedTime(&ms, t0, t1);
    fprintf(stderr, "progress seeds=%lld/%lld rate=%.1f seeds/s hits=%u\n", (long long)(done + n),
            (long long)count, (double)(done + n) / (ms / 1000.0), reported);
  }

  uint32_t rejected = 0;
  cuda_check(cudaMemcpy(&rejected, d_rejected, sizeof(uint32_t), cudaMemcpyDeviceToHost), "copy rejected");
  uint32_t variants = ((variant_mask & 1) ? 1 : 0) + ((variant_mask & 2) ? 1 : 0) + ((variant_mask & 4) ? 1 : 0);
  printf("{\"family\":\"%s\",\"label\":\"%s\",\"start\":%" PRId64 ",\"count\":%" PRId64
         ",\"stride\":%" PRId64 ",\"variants\":%u,\"rejected_keys\":%u,\"hash160_checked\":%lld,"
         "\"hits\":%u,\"index_records\":%llu,\"seconds\":%.3f,\"seeds_per_second\":%.1f}\n",
         FAMILY_NAMES[family], label ? label : "", start, count, stride, variants, rejected,
         (long long)((count - rejected) * (int64_t)variants), reported,
         (unsigned long long)record_count, ms / 1000.0, (double)count / (ms / 1000.0));

  if (out) fclose(out);
  cudaFree(d_tbl);
  cudaFree(d_bloom);
  cudaFree(d_records);
  cudaFree(d_hits);
  cudaFree(d_hit_count);
  cudaFree(d_rejected);
  return 0;
}
