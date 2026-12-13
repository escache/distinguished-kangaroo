// d1_search — CUDA Phase-3 D1 kangaroo over a HuntSlot
//
// STATUS: stub. Depends on herd_step CUDA module.
// HOST PATH TODAY: kangaroo_solver.runtime.backends_rust.RustD1SearchBackend
//   (pollard_kangaroo_fast → rust kangaroo_fast)

#ifndef CTHEORY_D1_SEARCH_CUH
#define CTHEORY_D1_SEARCH_CUH

#include <cstdint>

struct D1SearchConfig {
  uint64_t d1_lo[4];
  uint64_t d1_hi[4];
  // Q = P - (R1^3 + C1*R1^2)*G as compressed pubkey bytes (33)
  unsigned char q_compressed[33];
  int dp_bits;
  int tame_herds;
  uint64_t max_wild_steps;
};

#ifdef __cplusplus
extern "C" {
#endif

int d1_search_available(void);

// Returns 1 on hit (writes k_d1[4]), 0 on miss, -1 if stub/unavailable.
int d1_search_run(const D1SearchConfig *cfg, uint64_t k_d1[4]);

#ifdef __cplusplus
}
#endif

#endif
