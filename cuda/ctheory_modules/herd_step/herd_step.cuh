// herd_step — CUDA port of rust/kangaroo_fast KangarooHerd::step
//
// STATUS: stub / API scaffold. Implement device batch-add next.
// BASE REFERENCE: rust/kangaroo_fast/src/lib.rs (batch_add + KangarooHerd::step)
//
// Build (once kernels are filled in):
//   nvcc -O3 -arch=sm_80 -I cuda -I cuda/ctheory_modules/herd_step \
//        -o herd_step_cuda cuda/ctheory_modules/herd_step/herd_step.cu
//
#ifndef CTHEORY_HERD_STEP_CUH
#define CTHEORY_HERD_STEP_CUH

#include "../../secp256k1_gpu.cuh"

#include <cstdint>

// Lane state mirrors Rust herd: affine point + distance + jump table index.
struct HerdLane {
  fe x;
  fe y;
  uint64_t dist[4];  // distance mod n, 256-bit limbs
  int alive;
};

struct HerdStepConfig {
  int n_lanes;
  int n_jumps;       // power of two (Rust uses 32)
  int dp_bits;
  int use_negation;
};

// Host API (to be implemented):
//   herd_step_launch(cfg, lanes, jump_points, jump_scalars, out_hits, max_hits)
// Device kernel:
//   1) classify DP (top dp_bits of x)
//  2) select jump by x limbs
//   3) Montgomery batch inverse for affine adds across alive lanes
//   4) write DP hits (x_key, distance, herd_tag)

#ifdef __cplusplus
extern "C" {
#endif

// Returns 0 on success. Stub returns -1 until CUDA kernels land.
int herd_step_available(void);

int herd_step_launch(
    const HerdStepConfig *cfg,
    HerdLane *lanes,           // host or managed
    const fe *jump_x,          // [n_jumps]
    const fe *jump_y,
    const uint64_t *jump_dist, // [n_jumps][4] or flat
    uint64_t *out_x_key,       // [max_hits][4]
    uint64_t *out_dist,        // [max_hits][4]
    int *out_count,
    int max_hits);

#ifdef __cplusplus
}
#endif

#endif // CTHEORY_HERD_STEP_CUH
