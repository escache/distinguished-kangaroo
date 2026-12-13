// Host-only build of the family keystreams, for diffing the CUDA port against
// weak_entropy_families.py without a GPU.
//
//   g++ -O2 -o keystream_dump cuda/keystream_dump.cpp
//   ./keystream_dump php_mt_rand_legacy 0 8        # family start count
//   ./keystream_dump dotnet_system_random -- -5 3  # negative seeds
//
// Prints "<seed> <32-byte keystream hex>" per line, or "<seed> -" when the
// family cannot produce bytes for that seed.  tests/test_weak_entropy_cuda.py
// compares this against the Python model; cuda/weak_entropy_cuda.cu
// --dump-keys prints the same lines computed on the device.

#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "weak_entropy_keystreams.cuh"

int main(int argc, char **argv) {
  if (argc < 2 || strcmp(argv[1], "--list") == 0) {
    for (int i = 0; i < FAM_COUNT; i++) printf("%s\n", FAMILY_NAMES[i]);
    return argc < 2 ? 1 : 0;
  }
  int family = family_by_name(argv[1]);
  if (family < 0) {
    fprintf(stderr, "unknown family: %s\n", argv[1]);
    return 1;
  }
  int argi = 2;
  if (argi < argc && strcmp(argv[argi], "--") == 0) argi++;
  int64_t start = argi < argc ? strtoll(argv[argi], nullptr, 10) : 0;
  int64_t count = argi + 1 < argc ? strtoll(argv[argi + 1], nullptr, 10) : 8;
  int64_t stride = argi + 2 < argc ? strtoll(argv[argi + 2], nullptr, 10) : 1;

  for (int64_t i = 0; i < count; i++) {
    int64_t seed = start + i * stride;
    uint8_t key[32];
    if (!family_keystream(family, seed, key)) {
      printf("%" PRId64 " -\n", seed);
      continue;
    }
    printf("%" PRId64 " %s\n", seed, hex_of(key, 32).c_str());
  }
  return 0;
}
