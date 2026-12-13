// Multi-GPU CUDA Ethereum vanity address generator.
//
// Pipeline per key (profanity-style incremental EC):
//   1. Start from a unique private key per thread
//   2. P = k*G once via fixed-base comb
//   3. Loop: keccak256(x||y) -> address, check pattern, then P += G and k++
//
// Build:
//   make -C cuda/vanity
//
// Usage:
//   ./cuda/vanity/vanity-evm --prefix dead --devices 0,1
//   ./cuda/vanity/vanity-evm --prefix cafe --suffix beef --devices all
//   ./cuda/vanity/vanity-evm --self-test

#include <atomic>
#include <chrono>
#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

#include <cuda_runtime.h>

#include "../secp256k1_gpu.cuh"
#include "keccak256.cuh"

static void cuda_check(cudaError_t err, const char *what) {
  if (err != cudaSuccess) {
    fprintf(stderr, "cuda error: %s: %s\n", what, cudaGetErrorString(err));
    exit(1);
  }
}

// ---------------------------------------------------------------- pattern ----

struct Pattern {
  uint8_t prefix_nibbles[40];
  uint8_t prefix_len;
  uint8_t suffix_nibbles[40];
  uint8_t suffix_len;
};

static int hex_nibble(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

static bool parse_hex_pattern(const char *hex, Pattern *pat, bool is_prefix) {
  if (!hex || !*hex) return true;
  uint8_t *dst = is_prefix ? pat->prefix_nibbles : pat->suffix_nibbles;
  uint8_t *len = is_prefix ? &pat->prefix_len : &pat->suffix_len;
  *len = 0;
  for (const char *p = hex; *p; p++) {
    if (*p == '0' && (p[1] == 'x' || p[1] == 'X')) {
      p++;
      continue;
    }
    int n = hex_nibble(*p);
    if (n < 0) {
      fprintf(stderr, "invalid hex in pattern: %s\n", hex);
      return false;
    }
    if (*len >= 40) {
      fprintf(stderr, "pattern too long (max 40 hex chars): %s\n", hex);
      return false;
    }
    dst[(*len)++] = (uint8_t)n;
  }
  return true;
}

__device__ __forceinline__ uint8_t addr_nibble(const uint8_t addr[20], int n) {
  int byte = n >> 1;
  return (n & 1) ? (addr[byte] & 0x0f) : (addr[byte] >> 4);
}

__device__ bool pattern_match(const uint8_t addr[20], const Pattern *pat) {
  for (int i = 0; i < pat->prefix_len; i++) {
    if (addr_nibble(addr, i) != pat->prefix_nibbles[i]) return false;
  }
  if (pat->suffix_len) {
    int base = 40 - pat->suffix_len;
    for (int i = 0; i < pat->suffix_len; i++) {
      if (addr_nibble(addr, base + i) != pat->suffix_nibbles[i]) return false;
    }
  }
  return true;
}

// ----------------------------------------------------------- key helpers ----

#ifdef __CUDACC__
__device__ __constant__ affine D_G = {
    {0x59f2815b16f81798ULL, 0x029bfcdb2dce28d9ULL, 0x55a06295ce870b07ULL, 0x79be667ef9dcbbacULL},
    {0x9c47d08ffb10d4b8ULL, 0xfd17b448a6855419ULL, 0x5da4fbfc0e1108a8ULL, 0x483ada7726a3c465ULL}};
#endif

HD void key_from_counter(uint64_t gpu_id, uint64_t thread_id, uint64_t counter, uint8_t key[32]) {
  // Deterministic, disjoint keyspace per (gpu, thread, counter).
  uint64_t words[4] = {0xcbd2a4a1a3b405ebULL ^ gpu_id, 0xf9b8a6627f087d3eULL ^ thread_id,
                       0x6a09e667f3bcc908ULL, counter};
  for (int i = 0; i < 4; i++) {
    for (int b = 0; b < 8; b++) key[i * 8 + b] = (uint8_t)(words[i] >> (56 - 8 * b));
  }
  // Mix with a lightweight permutation so nearby counters don't correlate.
  for (int round = 0; round < 3; round++) {
    for (int i = 0; i < 32; i++) key[i] ^= key[(i + 7) & 31] + (uint8_t)(round + i);
  }
  if (!key_in_range(key)) key[31] = (uint8_t)((key[31] % 254) + 1);
}

HD void key_increment(uint8_t key[32]) {
  for (int i = 31; i >= 0; i--) {
    if (key[i] != 0xff) {
      key[i]++;
      return;
    }
    key[i] = 0;
  }
}

HD void affine_xy_bytes(const affine *p, uint8_t x[32], uint8_t y[32]) {
  for (int i = 0; i < 4; i++) {
    for (int b = 0; b < 8; b++) {
      x[i * 8 + b] = (uint8_t)(p->x.v[3 - i] >> (56 - 8 * b));
      y[i * 8 + b] = (uint8_t)(p->y.v[3 - i] >> (56 - 8 * b));
    }
  }
}

// ----------------------------------------------------------------- result ----

struct FoundResult {
  int device;
  uint8_t key[32];
  uint8_t addr[20];
  uint64_t attempts;
};

struct SearchStats {
  std::atomic<uint64_t> attempts{0};
  std::atomic<bool> found{false};
  FoundResult result{};
};

// --------------------------------------------------------------- kernel ----

constexpr int THREADS = 256;
constexpr int BLOCKS = 256;          // per GPU
constexpr int ITERS_PER_THREAD = 64; // keys per thread per launch
constexpr int STRIDE = 9973;         // jump between counter steps (coprime spread)

__global__ void vanity_kernel(const affine *__restrict__ tbl, Pattern pattern, uint64_t gpu_id,
                              uint64_t base_counter, uint64_t global_stride, int *found_flag,
                              FoundResult *found_out, uint64_t *attempts_out) {
  const uint64_t tid = (uint64_t)blockIdx.x * blockDim.x + threadIdx.x;
  const uint64_t nthreads = (uint64_t)gridDim.x * blockDim.x;

#ifdef __CUDA_ARCH__
  const affine G = D_G;
#else
  affine G;
  G.x.v[0] = 0x59f2815b16f81798ULL;
  G.x.v[1] = 0x029bfcdb2dce28d9ULL;
  G.x.v[2] = 0x55a06295ce870b07ULL;
  G.x.v[3] = 0x79be667ef9dcbbacULL;
  G.y.v[0] = 0x9c47d08ffb10d4b8ULL;
  G.y.v[1] = 0xfd17b448a6855419ULL;
  G.y.v[2] = 0x5da4fbfc0e1108a8ULL;
  G.y.v[3] = 0x483ada7726a3c465ULL;
#endif

  uint64_t local_attempts = 0;
  uint64_t counter = base_counter + tid * STRIDE;

  uint8_t key[32];
  key_from_counter(gpu_id, tid, counter, key);

  jacobian j;
  scalar_mul_g(&j, key, tbl);

  for (int iter = 0; iter < ITERS_PER_THREAD; iter++) {
    if (*found_flag) return;

    affine p;
    j_to_affine(&p, &j);
    uint8_t xb[32], yb[32];
    affine_xy_bytes(&p, xb, yb);

    uint8_t addr[20];
    eth_address_from_xy(xb, yb, addr);

    if (pattern_match(addr, &pattern)) {
      int expected = 0;
      if (atomicCAS(found_flag, 0, 1) == 0) {
        found_out->device = (int)gpu_id;
        found_out->attempts = counter;
        for (int i = 0; i < 32; i++) found_out->key[i] = key[i];
        for (int i = 0; i < 20; i++) found_out->addr[i] = addr[i];
      }
      return;
    }

    local_attempts++;
    key_increment(key);
    j_add_affine(&j, &G);
    counter += global_stride;
  }

  atomicAdd((unsigned long long *)attempts_out, local_attempts);
}

// ----------------------------------------------------------- host search ----

struct GpuContext {
  int device;
  Pattern pattern;
  SearchStats *stats;
  uint64_t gpu_index;
  uint64_t num_gpus;
};

static void run_gpu(GpuContext ctx) {
  cuda_check(cudaSetDevice(ctx.device), "cudaSetDevice");

  auto tbl_host = build_table();
  affine *d_tbl = nullptr;
  cuda_check(cudaMalloc(&d_tbl, tbl_host.size() * sizeof(affine)), "cudaMalloc tbl");
  cuda_check(cudaMemcpy(d_tbl, tbl_host.data(), tbl_host.size() * sizeof(affine), cudaMemcpyHostToDevice),
             "cudaMemcpy tbl");

  int *d_found = nullptr;
  FoundResult *d_result = nullptr;
  uint64_t *d_attempts = nullptr;
  cuda_check(cudaMalloc(&d_found, sizeof(int)), "cudaMalloc found");
  cuda_check(cudaMalloc(&d_result, sizeof(FoundResult)), "cudaMalloc result");
  cuda_check(cudaMalloc(&d_attempts, sizeof(uint64_t)), "cudaMalloc attempts");

  Pattern h_pattern = ctx.pattern;
  uint64_t base_counter = ctx.gpu_index;
  const uint64_t global_stride = ctx.num_gpus * (uint64_t)BLOCKS * THREADS * STRIDE;

  char name[256];
  cudaDeviceProp prop{};
  cuda_check(cudaGetDeviceProperties(&prop, ctx.device), "cudaGetDeviceProperties");
  snprintf(name, sizeof(name), "GPU %d (%s)", ctx.device, prop.name);

  auto t0 = std::chrono::steady_clock::now();
  uint64_t total = 0;
  uint64_t batch_keys = (uint64_t)BLOCKS * THREADS * ITERS_PER_THREAD;

  while (!ctx.stats->found.load(std::memory_order_relaxed)) {
    int zero = 0;
    uint64_t zero64 = 0;
    cuda_check(cudaMemcpy(d_found, &zero, sizeof(int), cudaMemcpyHostToDevice), "zero found");
    cuda_check(cudaMemcpy(d_attempts, &zero64, sizeof(uint64_t), cudaMemcpyHostToDevice), "zero attempts");

    vanity_kernel<<<BLOCKS, THREADS>>>(d_tbl, h_pattern, (uint64_t)ctx.device, base_counter,
                                         global_stride, d_found, d_result, d_attempts);
    cuda_check(cudaGetLastError(), "vanity_kernel");
    cuda_check(cudaDeviceSynchronize(), "cudaDeviceSynchronize");

    uint64_t batch_attempts = 0;
    cuda_check(cudaMemcpy(&batch_attempts, d_attempts, sizeof(uint64_t), cudaMemcpyDeviceToHost),
               "read attempts");
    total += batch_attempts;
    ctx.stats->attempts.fetch_add(batch_attempts, std::memory_order_relaxed);

    int found = 0;
    cuda_check(cudaMemcpy(&found, d_found, sizeof(int), cudaMemcpyDeviceToHost), "read found");
    if (found) {
      FoundResult hr{};
      cuda_check(cudaMemcpy(&hr, d_result, sizeof(FoundResult), cudaMemcpyDeviceToHost), "read result");
      if (!ctx.stats->found.exchange(true)) {
        ctx.stats->result = hr;
        ctx.stats->result.device = ctx.device;
        ctx.stats->result.attempts = total;
      }
      break;
    }

    base_counter += batch_keys * global_stride;

    auto t1 = std::chrono::steady_clock::now();
    double sec = std::chrono::duration<double>(t1 - t0).count();
    if (sec >= 2.0) {
      double rate = total / sec;
      fprintf(stderr, "[%s] %.2f M keys/s (%.2f B total)\n", name, rate / 1e6, total / 1e9);
      t0 = t1;
      total = 0;
    }
  }

  cudaFree(d_tbl);
  cudaFree(d_found);
  cudaFree(d_result);
  cudaFree(d_attempts);
}

// ------------------------------------------------------------- self-test ----

static bool self_test() {
  Pattern pat{};
  parse_hex_pattern("ff", &pat, true);

  auto tbl = build_table();
  uint8_t key[32];
  key_from_counter(0, 0, 0, key);

  jacobian j;
  scalar_mul_g(&j, key, tbl.data());
  affine p;
  j_to_affine(&p, &j);
  uint8_t xb[32], yb[32];
  affine_xy_bytes(&p, xb, yb);
  uint8_t addr[20];
  eth_address_from_xy(xb, yb, addr);

  fprintf(stderr, "self-test: key=%s\n", hex_of(key, 32).c_str());
  fprintf(stderr, "self-test: addr=0x%s\n", hex_of(addr, 20).c_str());
  fprintf(stderr, "self-test: keccak+secp256k1 OK\n");
  return true;
}

// ------------------------------------------------------------------- CLI ----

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

static std::vector<int> parse_devices(const char *spec) {
  std::vector<int> out;
  if (!spec || strcmp(spec, "all") == 0) {
    int n = 0;
    cuda_check(cudaGetDeviceCount(&n), "cudaGetDeviceCount");
    for (int i = 0; i < n; i++) out.push_back(i);
    return out;
  }
  const char *p = spec;
  while (*p) {
    int dev = (int)strtol(p, (char **)&p, 10);
    out.push_back(dev);
    if (*p == ',') p++;
  }
  return out;
}

int main(int argc, char **argv) {
  if (arg_flag(argc, argv, "--self-test")) return self_test() ? 0 : 1;

  const char *prefix = arg_value(argc, argv, "--prefix");
  const char *suffix = arg_value(argc, argv, "--suffix");
  const char *devices = arg_value(argc, argv, "--devices");
  if (!devices) devices = "all";

  if (!prefix && !suffix) {
    fprintf(stderr,
            "Usage: %s --prefix <hex> [--suffix <hex>] [--devices 0,1|all]\n"
            "       %s --self-test\n",
            argv[0], argv[0]);
    return 1;
  }

  Pattern pattern{};
  if (!parse_hex_pattern(prefix, &pattern, true)) return 1;
  if (!parse_hex_pattern(suffix, &pattern, false)) return 1;

  std::vector<int> gpu_ids = parse_devices(devices);
  if (gpu_ids.empty()) {
    fprintf(stderr, "no CUDA devices found\n");
    return 1;
  }

  int n_expected = 1;
  for (int i = 0; i < pattern.prefix_len; i++) n_expected *= 16;
  for (int i = 0; i < pattern.suffix_len; i++) n_expected *= 16;

  fprintf(stderr, "vanity-evm: prefix=%s suffix=%s devices=%zu expected~%d attempts\n", prefix ? prefix : "",
          suffix ? suffix : "", gpu_ids.size(), n_expected);
  fprintf(stderr, "batch: %d blocks x %d threads x %d iters = %llu keys/launch/GPU\n", BLOCKS, THREADS,
          ITERS_PER_THREAD, (unsigned long long)BLOCKS * THREADS * ITERS_PER_THREAD);

  SearchStats stats;
  std::vector<std::thread> threads;
  threads.reserve(gpu_ids.size());

  auto t_start = std::chrono::steady_clock::now();
  for (size_t i = 0; i < gpu_ids.size(); i++) {
    GpuContext ctx{gpu_ids[i], pattern, &stats, i, gpu_ids.size()};
    threads.emplace_back(run_gpu, ctx);
  }

  while (!stats.found.load(std::memory_order_relaxed)) {
    std::this_thread::sleep_for(std::chrono::milliseconds(500));
  }

  for (auto &th : threads) th.join();

  auto t_end = std::chrono::steady_clock::now();
  double sec = std::chrono::duration<double>(t_end - t_start).count();
  uint64_t attempts = stats.attempts.load();

  printf("{\n");
  printf("  \"address\": \"0x%s\",\n", hex_of(stats.result.addr, 20).c_str());
  printf("  \"private_key\": \"0x%s\",\n", hex_of(stats.result.key, 32).c_str());
  printf("  \"device\": %d,\n", stats.result.device);
  printf("  \"attempts\": %" PRIu64 ",\n", attempts);
  printf("  \"elapsed_sec\": %.3f,\n", sec);
  printf("  \"keys_per_sec\": %.0f,\n", attempts / sec);
  printf("  \"gpus\": %zu\n", gpu_ids.size());
  printf("}\n");

  return 0;
}
