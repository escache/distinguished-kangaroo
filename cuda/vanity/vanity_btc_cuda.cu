// Multi-GPU CUDA Bitcoin legacy (P2PKH) vanity address generator.
//
// Pipeline (profanity-style incremental EC):
//   k -> P = k*G -> compressed pubkey -> hash160 -> base58check -> prefix match
//   then P += G for next key.
//
// Build:  make -C cuda/vanity vanity-btc
// Run:    ./cuda/vanity/vanity-btc --prefix 1Love --devices all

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
#include "base58.cuh"

static void cuda_check(cudaError_t err, const char *what) {
  if (err != cudaSuccess) {
    fprintf(stderr, "cuda error: %s: %s\n", what, cudaGetErrorString(err));
    exit(1);
  }
}

// ---------------------------------------------------------------- pattern ----

struct BtcPattern {
  char prefix[28];
  uint8_t prefix_len;
  char suffix[28];
  uint8_t suffix_len;
};

static bool valid_base58_char(char c) {
  return (c >= '1' && c <= '9') || (c >= 'A' && c <= 'H') || (c >= 'J' && c <= 'N') ||
         (c >= 'P' && c <= 'Z') || (c >= 'a' && c <= 'k') || (c >= 'm' && c <= 'z');
}

static bool parse_btc_pattern(const char *text, BtcPattern *pat, bool is_prefix) {
  if (!text || !*text) return true;
  char *dst = is_prefix ? pat->prefix : pat->suffix;
  uint8_t *len = is_prefix ? &pat->prefix_len : &pat->suffix_len;
  *len = 0;
  for (const char *p = text; *p; p++) {
    if (!valid_base58_char(*p)) {
      fprintf(stderr, "invalid base58 char '%c' in pattern: %s\n", *p, text);
      return false;
    }
    if (*len >= 27) {
      fprintf(stderr, "pattern too long (max 27 chars): %s\n", text);
      return false;
    }
    dst[(*len)++] = *p;
  }
  dst[*len] = '\0';
  return true;
}

__device__ bool btc_pattern_match(const char *addr, const BtcPattern *pat) {
  for (int i = 0; i < pat->prefix_len; i++) {
    if (addr[i] != pat->prefix[i]) return false;
  }
  if (pat->suffix_len) {
    int alen = 0;
    while (alen < 35 && addr[alen]) alen++;
    if (alen < pat->suffix_len) return false;
    int base = alen - pat->suffix_len;
    for (int i = 0; i < pat->suffix_len; i++) {
      if (addr[base + i] != pat->suffix[i]) return false;
    }
  }
  return true;
}

// ----------------------------------------------------------- crypto path ----

#ifdef __CUDACC__
__device__ __constant__ affine D_G = {
    {0x59f2815b16f81798ULL, 0x029bfcdb2dce28d9ULL, 0x55a06295ce870b07ULL, 0x79be667ef9dcbbacULL},
    {0x9c47d08ffb10d4b8ULL, 0xfd17b448a6855419ULL, 0x5da4fbfc0e1108a8ULL, 0x483ada7726a3c465ULL}};
#endif

HD void key_from_counter(uint64_t gpu_id, uint64_t thread_id, uint64_t counter, uint8_t key[32]) {
  uint64_t words[4] = {0x6a09e667bb67ae85ULL ^ gpu_id, 0x3c6ef372a54ff53aULL ^ thread_id,
                       0x510e527f9b05688cULL, counter ^ 0x1f83d9ab5be0cd19ULL};
  for (int i = 0; i < 4; i++) {
    for (int b = 0; b < 8; b++) key[i * 8 + b] = (uint8_t)(words[i] >> (56 - 8 * b));
  }
  for (int round = 0; round < 3; round++) {
    for (int i = 0; i < 32; i++) key[i] ^= key[(i + 11) & 31] + (uint8_t)(round + i);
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

HD void jacobian_to_compressed_hash160(const jacobian *j, uint8_t h160[20]) {
  affine p;
  j_to_affine(&p, j);
  uint8_t buf[33];
  buf[0] = (p.y.v[0] & 1) ? 0x03 : 0x02;
  for (int i = 0; i < 4; i++) {
    for (int b = 0; b < 8; b++) buf[1 + i * 8 + b] = (uint8_t)(p.x.v[3 - i] >> (56 - 8 * b));
  }
  hash160(buf, 33, h160);
}

HD void hash160_to_p2pkh_address(const uint8_t h160[20], char addr[36]) {
  uint8_t body[25];
  body[0] = 0x00;  // mainnet P2PKH
  for (int i = 0; i < 20; i++) body[1 + i] = h160[i];
  uint8_t s1[32], s2[32];
  sha256(body, 21, s1);
  sha256(s1, 32, s2);
  for (int i = 0; i < 4; i++) body[21 + i] = s2[i];
  base58_encode_25(body, addr, 36);
}

static std::string privkey_to_wif(const uint8_t key[32]) {
  uint8_t payload[34];
  payload[0] = 0x80;
  memcpy(payload + 1, key, 32);
  payload[33] = 0x01;
  uint8_t s1[32], s2[32];
  sha256(payload, 34, s1);
  sha256(s1, 32, s2);
  uint8_t full[38];
  memcpy(full, payload, 34);
  memcpy(full + 34, s2, 4);
  char wif[60];
  base58_encode(full, 38, wif, sizeof(wif));
  return wif;
}

// ----------------------------------------------------------------- result ----

struct FoundResult {
  int device;
  uint8_t key[32];
  uint8_t h160[20];
  char address[36];
  uint64_t attempts;
};

struct SearchStats {
  std::atomic<uint64_t> attempts{0};
  std::atomic<bool> found{false};
  FoundResult result{};
};

// ----------------------------------------------------------- tunables ----

struct KernelConfig {
  int blocks;
  int threads;
  int iters;
};

static KernelConfig g_cfg = {1024, 256, 512};

constexpr int STRIDE = 9973;
constexpr int FOUND_CHECK_MASK = 63;

// --------------------------------------------------------------- kernel ----

__global__ void __launch_bounds__(256) vanity_btc_kernel(const affine *__restrict__ tbl, BtcPattern pattern,
                                                         uint64_t gpu_id, uint64_t base_counter,
                                                         uint64_t global_stride, int *found_flag,
                                                         FoundResult *found_out, uint64_t *attempts_out,
                                                         int iters_per_thread) {
  const uint64_t tid = (uint64_t)blockIdx.x * blockDim.x + threadIdx.x;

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

  for (int iter = 0; iter < iters_per_thread; iter++) {
    if ((iter & FOUND_CHECK_MASK) == 0 && *found_flag) return;

    uint8_t h160[20];
    jacobian_to_compressed_hash160(&j, h160);

    char addr[36];
    hash160_to_p2pkh_address(h160, addr);

    if (btc_pattern_match(addr, &pattern)) {
      if (atomicCAS(found_flag, 0, 1) == 0) {
        found_out->device = (int)gpu_id;
        found_out->attempts = counter;
        for (int i = 0; i < 32; i++) found_out->key[i] = key[i];
        for (int i = 0; i < 20; i++) found_out->h160[i] = h160[i];
        for (int i = 0; addr[i] && i < 35; i++) found_out->address[i] = addr[i];
        found_out->address[35] = '\0';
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
  BtcPattern pattern;
  SearchStats *stats;
  uint64_t gpu_index;
  uint64_t num_gpus;
  KernelConfig cfg;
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

  BtcPattern h_pattern = ctx.pattern;
  uint64_t base_counter = ctx.gpu_index;
  const uint64_t global_stride =
      ctx.num_gpus * (uint64_t)ctx.cfg.blocks * ctx.cfg.threads * STRIDE;

  char name[256];
  cudaDeviceProp prop{};
  cuda_check(cudaGetDeviceProperties(&prop, ctx.device), "cudaGetDeviceProperties");
  snprintf(name, sizeof(name), "GPU %d (%s)", ctx.device, prop.name);

  auto t0 = std::chrono::steady_clock::now();
  uint64_t window = 0;
  uint64_t batch_keys = (uint64_t)ctx.cfg.blocks * ctx.cfg.threads * ctx.cfg.iters;

  while (!ctx.stats->found.load(std::memory_order_relaxed)) {
    int zero = 0;
    uint64_t zero64 = 0;
    cuda_check(cudaMemcpy(d_found, &zero, sizeof(int), cudaMemcpyHostToDevice), "zero found");
    cuda_check(cudaMemcpy(d_attempts, &zero64, sizeof(uint64_t), cudaMemcpyHostToDevice), "zero attempts");

    vanity_btc_kernel<<<ctx.cfg.blocks, ctx.cfg.threads>>>(
        d_tbl, h_pattern, (uint64_t)ctx.device, base_counter, global_stride, d_found, d_result,
        d_attempts, ctx.cfg.iters);
    cuda_check(cudaGetLastError(), "vanity_btc_kernel");
    cuda_check(cudaDeviceSynchronize(), "cudaDeviceSynchronize");

    uint64_t batch_attempts = 0;
    cuda_check(cudaMemcpy(&batch_attempts, d_attempts, sizeof(uint64_t), cudaMemcpyDeviceToHost),
               "read attempts");
    window += batch_attempts;
    ctx.stats->attempts.fetch_add(batch_attempts, std::memory_order_relaxed);

    int found = 0;
    cuda_check(cudaMemcpy(&found, d_found, sizeof(int), cudaMemcpyDeviceToHost), "read found");
    if (found) {
      FoundResult hr{};
      cuda_check(cudaMemcpy(&hr, d_result, sizeof(FoundResult), cudaMemcpyDeviceToHost), "read result");
      if (!ctx.stats->found.exchange(true)) {
        ctx.stats->result = hr;
        ctx.stats->result.device = ctx.device;
      }
      break;
    }

    base_counter += batch_keys * global_stride;

    auto t1 = std::chrono::steady_clock::now();
    double sec = std::chrono::duration<double>(t1 - t0).count();
    if (sec >= 2.0) {
      double rate = window / sec;
      fprintf(stderr, "[%s] %.2f M keys/s\n", name, rate / 1e6);
      t0 = t1;
      window = 0;
    }
  }

  cudaFree(d_tbl);
  cudaFree(d_found);
  cudaFree(d_result);
  cudaFree(d_attempts);
}

// ------------------------------------------------------------- self-test ----

static bool self_test() {
  auto tbl = build_table();
  uint8_t key[32] = {0};
  key[31] = 1;

  jacobian j;
  scalar_mul_g(&j, key, tbl.data());
  uint8_t h160[20];
  jacobian_to_compressed_hash160(&j, h160);
  char addr[36];
  hash160_to_p2pkh_address(h160, addr);

  std::string expect = base58check(0, h160);
  if (expect != addr) {
    fprintf(stderr, "FAIL: address mismatch\n  got %s\n  exp %s\n", addr, expect.c_str());
    return false;
  }
  fprintf(stderr, "self-test OK: key=0x01 addr=%s\n", addr);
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

static int arg_int(int argc, char **argv, const char *name, int fallback) {
  const char *v = arg_value(argc, argv, name);
  return v ? atoi(v) : fallback;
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
    out.push_back((int)strtol(p, (char **)&p, 10));
    if (*p == ',') p++;
  }
  return out;
}

static uint64_t estimate_difficulty(const BtcPattern *pat) {
  uint64_t d = 1;
  for (int i = 0; i < pat->prefix_len; i++) d *= 58;
  for (int i = 0; i < pat->suffix_len; i++) d *= 58;
  return d;
}

int main(int argc, char **argv) {
  if (arg_flag(argc, argv, "--self-test")) return self_test() ? 0 : 1;

  const char *prefix = arg_value(argc, argv, "--prefix");
  const char *suffix = arg_value(argc, argv, "--suffix");
  const char *devices = arg_value(argc, argv, "--devices");
  if (!devices) devices = "all";

  KernelConfig cfg;
  cfg.blocks = arg_int(argc, argv, "--blocks", g_cfg.blocks);
  cfg.threads = arg_int(argc, argv, "--threads", g_cfg.threads);
  cfg.iters = arg_int(argc, argv, "--iters", g_cfg.iters);

  if (!prefix && !suffix) {
    fprintf(stderr,
            "Bitcoin legacy (P2PKH) vanity generator\n\n"
            "Usage: %s --prefix <base58> [--suffix <base58>] [options]\n\n"
            "Options:\n"
            "  --devices 0,1|all   GPUs to use (default: all)\n"
            "  --blocks N          CUDA blocks per launch (default: %d)\n"
            "  --threads N         threads per block (default: %d)\n"
            "  --iters N           keys per thread per launch (default: %d)\n"
            "  --self-test         verify base58/hash160\n",
            argv[0], g_cfg.blocks, g_cfg.threads, g_cfg.iters);
    return 1;
  }

  BtcPattern pattern{};
  if (!parse_btc_pattern(prefix, &pattern, true)) return 1;
  if (!parse_btc_pattern(suffix, &pattern, false)) return 1;

  std::vector<int> gpu_ids = parse_devices(devices);
  if (gpu_ids.empty()) {
    fprintf(stderr, "no CUDA devices found\n");
    return 1;
  }

  uint64_t batch = (uint64_t)cfg.blocks * cfg.threads * cfg.iters;
  fprintf(stderr,
          "vanity-btc: prefix=%s suffix=%s gpus=%zu difficulty~%" PRIu64
          "\n  launch: %d blocks x %d threads x %d iters = %.2f M keys/GPU/launch\n",
          prefix ? prefix : "", suffix ? suffix : "", gpu_ids.size(), estimate_difficulty(&pattern),
          cfg.blocks, cfg.threads, cfg.iters, batch / 1e6);

  SearchStats stats;
  std::vector<std::thread> threads;
  auto t_start = std::chrono::steady_clock::now();

  for (size_t i = 0; i < gpu_ids.size(); i++) {
    GpuContext ctx{(int)gpu_ids[i], pattern, &stats, i, gpu_ids.size(), cfg};
    threads.emplace_back(run_gpu, ctx);
  }

  while (!stats.found.load(std::memory_order_relaxed)) {
    std::this_thread::sleep_for(std::chrono::milliseconds(200));
  }
  for (auto &th : threads) th.join();

  auto t_end = std::chrono::steady_clock::now();
  double sec = std::chrono::duration<double>(t_end - t_start).count();
  uint64_t attempts = stats.attempts.load();
  std::string wif = privkey_to_wif(stats.result.key);

  printf("{\n");
  printf("  \"address\": \"%s\",\n", stats.result.address);
  printf("  \"private_key_hex\": \"0x%s\",\n", hex_of(stats.result.key, 32).c_str());
  printf("  \"private_key_wif\": \"%s\",\n", wif.c_str());
  printf("  \"hash160\": \"%s\",\n", hex_of(stats.result.h160, 20).c_str());
  printf("  \"device\": %d,\n", stats.result.device);
  printf("  \"attempts\": %" PRIu64 ",\n", attempts);
  printf("  \"elapsed_sec\": %.3f,\n", sec);
  printf("  \"keys_per_sec\": %.0f,\n", attempts / sec);
  printf("  \"gpus\": %zu\n", gpu_ids.size());
  printf("}\n");

  return 0;
}
