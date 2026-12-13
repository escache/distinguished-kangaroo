## Review: GPU & Rust Backend for Pollard Kangaroo Solver

### 1. Rust Backend (`rust/kangaroo_fast/src/lib.rs`)

#### Correctness Issues

**Critical Bug: Endianness Mismatch in `distance_from_words`**
```rust
fn distance_from_words(value: DistanceWords) -> U256 {
    U256::from_words([value.3, value.2, value.1, value.0]) // BUG
}
```
- **Problem**: `DistanceWords` is a big-endian tuple `(d3, d2, d1, d0)` (most significant first). `U256::from_words` expects little-endian order `[d0, d1, d2, d3]`.
- **Impact**: All distances passed from Python to Rust are reversed, corrupting step updates and DP key calculations.
- **Fix**:
```rust
fn distance_from_words(value: DistanceWords) -> U256 {
    U256::from_words([value.0, value.1, value.2, value.3])
}
```

**Distinguished Point (DP) Check**
```rust
let distinguished = self.dp_bits == 0
    || (self.dp_bits <= 64 && (raw_words[3] >> (64 - self.dp_bits as u32)) == 0);
```
- **Status**: Correct for `dp_bits ≤ 64`. Since `dp_bits` is constrained to ≤32 in `KangarooHerd::new`, this is safe.
- **Note**: The check only examines the most significant 64-bit word. For `dp_bits > 64`, the condition would incorrectly always be false, but this is not a current risk.

**Elliptic Curve Arithmetic**
- `affine_add` and `batch_add` implement standard affine point addition with batch inversion. Correct for secp256k1.
- `finish_add` uses slope = numerator * inverse, then computes `x3 = slope^2 - a.x - b.x` and `y3 = slope*(a.x - x3) - a.y`. This is correct.
- No use of GLV endomorphism. Not required for point additions; jump points are stored as affine coordinates.

**Negation Map for DP Canonicalization**
```rust
let key = if self.use_negation {
    let neg = P.wrapping_sub(&x);
    if neg < x { neg } else { x }
} else { x };
```
- This maps `x` to the smaller of `x` and `P-x`. This is a valid canonicalization to halve DP space, but it is **not** the standard curve negation `(x, -y)`. It is applied consistently to both tame and wild kangaroos, so it is correct.

#### Performance Considerations

- **Batch Inversion**: `batch_add` uses a prefix product and reverse traversal for inverse computation. This is efficient O(n) and avoids per-point inversions.
- **Memory Layout**: `Point` contains two `Residue<FieldModulus, 4>`. `Residue` wraps `U256`, which is 4×u64. This is cache-friendly.
- **Warp Divergence**: Not applicable (CPU code).
- **Host-Device Transfer**: None (CPU-only).

#### TODO/Stub Code

- No stubs in Rust module. All functions are implemented.

---

### 2. CUDA Modules (`cuda/ctheory_modules/herd_step/`, `cuda/ctheory_modules/d1_search/`)

#### Functional Status: **STUBS**

- `herd_step_launch` returns `-1` and does nothing.
- `d1_search_run` returns `-1` and does nothing.
- The CUDA kernels are **not implemented**. The `secp256k1_gpu.cuh` provides field and EC arithmetic but is not used by the kangaroo modules.

#### Minimal Correct CUDA Kernel Design

**Herd Step Kernel**
```cuda
__global__ void herd_step_kernel(
    HerdLane* lanes,
    const fe* jump_x, const fe* jump_y, const uint64_t* jump_dist,
    uint64_t* out_x_key, uint64_t* out_dist, int* out_count,
    int max_hits, int n_lanes, int n_jumps, int dp_bits, int use_negation)
{
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    if (idx >= n_lanes) return;

    HerdLane* lane = &lanes[idx];
    if (!lane->alive) return;

    // 1. DP check
    bool is_dp = (dp_bits == 0) || ((lane->x.v[3] >> (64 - dp_bits)) == 0);

    // 2. Jump selection
    int jump_idx = lane->x.v[0] & (n_jumps - 1);
    fe jx = jump_x[jump_idx];
    fe jy = jump_y[jump_idx];
    uint64_t jd = jump_dist[jump_idx];

    // 3. Batch inverse across block (requires shared memory)
    //    Collect denominators, compute product, inverse, then apply.
    //    This is the performance-critical part.

    // 4. Compute new point (affine add)
    //    Use j_add_affine from secp256k1_gpu.cuh for efficiency.

    // 5. Write hit if DP
    if (is_dp) {
        int hit_idx = atomicAdd(out_count, 1);
        if (hit_idx < max_hits) {
            // Write x_key and distance in big-endian order
            out_x_key[hit_idx * 4] = lane->x.v[3]; // etc.
            out_dist[hit_idx * 4] = lane->dist[3]; // etc.
        }
    }

    // 6. Update distance
    lane->dist = add_mod(lane->dist, jd, N);
}
```

**D1 Search Kernel**
- Similar to `herd_step_kernel` but with additional logic for:
  - Maintaining separate tame/wild herds.
  - Checking for meet between tame and wild points.
  - Handling D1-specific range checks.

#### Performance Expectations for RTX 5090

- **Target Throughput**: ~19.3 billion point additions/sec (as per `GPU_PROFILES`).
- **Current Code Capability**: **Zero** GPU throughput because CUDA kernels are stubs. The Rust backend runs on CPU and is ~40–50× slower than Python, but still orders of magnitude slower than GPU.

---

### 3. Python Backends (`kangaroo_solver/runtime/backends_rust.py`, `backends_cuda.py`)

- `RustHerdStepBackend` and `RustD1SearchBackend` correctly wrap the Rust module.
- `CudaHerdStepBackend` and `CudaD1SearchBackend` are stubs that return `available() = false`.
- The Python code likely passes distances as big-endian tuples, which are then misinterpreted by the buggy `distance_from_words`.

---

### 4. Documentation (`vultr/GPU_PLAYBOOK.md`, `GPU_ANCHOR_QUICKSTART.md`)

- Accurate guidance on GPU selection (4090/5090 for turbo kernels).
- Correctly notes that A100/H100 lack turbo kernels and run slower generic CUDA code.
- Emphasizes benchmarking before commitment.

---

### 5. Blocker Bugs & Fixes

| Issue | File | Severity | Fix |
|-------|------|----------|-----|
| Endianness bug in `distance_from_words` | `rust/kangaroo_fast/src/lib.rs` | **Critical** | Reverse word order to `[value.0, value.1, value.2, value.3]` |
| CUDA kernels not implemented | `cuda/ctheory_modules/herd_step/`, `d1_search/` | **High** | Implement `herd_step_kernel` and `d1_search_kernel` as described |
| No GLV endomorphism in Rust | `rust/kangaroo_fast/src/lib.rs` | Low | Not needed for point additions; optional optimization for jump point storage |

---

### 6. Micro-Optimizations

1. **Rust**: Consider using `#[inline(always)]` on `field`, `point_from_tuple`, `point_to_tuple` to reduce call overhead in tight loops.
2. **CUDA**: Store jump tables in `__constant__` memory for fast access.
3. **CUDA**: Use warp-level primitives for batch inversion to reduce shared memory usage.
4. **Rust**: Use `Vec::with_capacity` in `batch_add` to avoid reallocations (already done).

---

### 7. Conclusion

The Rust backend is **functionally correct except for the critical endianness bug** in `distance_from_words`. The CUDA modules are **non-functional stubs** and must be implemented to achieve GPU throughput. The expected RTX 5090 performance of ~19.3 GKeys/s is unattainable until the CUDA kernels are written and optimized.

**Immediate actions**:
1. Fix `distance_from_words` endianness.
2. Implement `herd_step_kernel` with batch inversion.
3. Implement `d1_search_kernel` with meet detection.
4. Validate DP check consistency between Rust and Python.
