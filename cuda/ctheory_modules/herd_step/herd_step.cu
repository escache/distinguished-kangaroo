// Stub compilation unit for herd_step CUDA module.
#include "herd_step.cuh"

extern "C" int herd_step_available(void) {
  // Flip to 1 and touch ../.ready when kernels are real.
  return 0;
}

extern "C" int herd_step_launch(
    const HerdStepConfig *cfg,
    HerdLane *lanes,
    const fe *jump_x,
    const fe *jump_y,
    const uint64_t *jump_dist,
    uint64_t *out_x_key,
    uint64_t *out_dist,
    int *out_count,
    int max_hits) {
  (void)cfg;
  (void)lanes;
  (void)jump_x;
  (void)jump_y;
  (void)jump_dist;
  (void)out_x_key;
  (void)out_dist;
  (void)max_hits;
  if (out_count) *out_count = 0;
  return -1; // not implemented — use Rust base
}
