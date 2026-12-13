#include "d1_search.cuh"

extern "C" int d1_search_available(void) { return 0; }

extern "C" int d1_search_run(const D1SearchConfig *cfg, uint64_t k_d1[4]) {
  (void)cfg;
  if (k_d1) {
    k_d1[0] = k_d1[1] = k_d1[2] = k_d1[3] = 0;
  }
  return -1; // use Rust base until CUDA herd_step is ready
}
