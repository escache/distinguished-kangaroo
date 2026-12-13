I'll validate each prior finding against the actual source code.

## Validation Results

### 1. **Blocker: Rust distance interpretation bug** - **FALSE POSITIVE**

The prior finding claims `U256::from_words([value.3, value.2, value.1, value.0])` treats the first element as LSB but Python sends distances in big-endian order. However, examining the code:

**Python side** (`kangaroo_solver/fast_ec.py`):
```python
def _distance_words(distance: int) -> tuple[int, int, int, int]:
    return (
        (distance >> 192) & ((1 << 64) - 1),  # MSB
        (distance >> 128) & ((1 << 64) - 1),
        (distance >> 64) & ((1 << 64) - 1),
        distance & ((1 << 64) - 1),            # LSB
    )
```
Returns (MSB, ..., LSB) - big-endian order.

**Rust side** (`rust/kangaroo_fast/src/lib.rs`):
```rust
fn distance_from_words(value: DistanceWords) -> U256 {
    U256::from_words([value.3, value.2, value.1, value.0])
}
```

The Rust `U256::from_words` expects little-endian (first element = LSB). The Python code sends big-endian. The Rust code **correctly reverses** the order to convert from Python's big-endian to Rust's little-endian. This is the same pattern used in `point_from_tuple`. The code is **correct**.

### 2. **High: Floating-point cubic root in C-Theory decomposition** - **REAL**

**File:** `kangaroo_solver/ctheory.py`  
**Lines:** `decompose_level1` (line ~395) and `decompose_level2` (line ~410)

```python
def decompose_level1(k: int) -> tuple[int, int, int]:
    r1 = int(k ** (1 / 3))  # Uses floating-point!
    ...

def decompose_level2(r1: int) -> tuple[int, int, int]:
    r2 = int(r1 ** (1 / 3))  # Uses floating-point!
```

These use `int(k ** (1/3))` which can be off by one for large 256-bit integers due to floating-point precision limits. The code already has `int_cbrt` function (line ~673) used for levels 3-8:

```python
def int_cbrt(n: int) -> int:
    if n <= 0:
        return 0
    x = int(n ** (1 / 3))
    while (x + 1) ** 3 <= n:
        x += 1
    while x**3 > n:
        x -= 1
    return x
```

**Fix:** Replace `int(k ** (1/3))` with `int_cbrt(k)` in both functions.

### 3. **Medium: Tame kangaroo herd size may be excessive for large widths** - **REAL (but overstated)**

**File:** `kangaroo_solver/kangaroo.py`  
**Lines:** `_kangaroo_count` (line ~115)

```python
def _kangaroo_count(width: int) -> int:
    root = max(1, int(math.isqrt(width)))
    return min(128, max(16, root // 4096))
```

For width ≈ 2^128, `root = 2^64`, `root // 4096 = 2^52`, but capped at 128. So it returns 128. The prior finding says "128 × 150M tame steps" but `tame_steps` is computed separately:

```python
tame_steps = min(max_wild_steps // 2, max(100_000, sqrt_w * 24))
```

For width 2^128, `sqrt_w = 2^64`, so `tame_steps = min(max_wild_steps//2, 2^64 * 24)` which is capped by `max_wild_steps//2`. The total tame operations would be `tame_kangaroos * tame_steps`, not `tame_kangaroos * 150M` as claimed. The issue is real but the severity is lower than stated.

**Fix:** Consider capping `tame_kangaroos` more aggressively for CPU runs, e.g., `tame_kangaroos = min(tame_kangaroos, 32)` when `native_available()` is false.

### 4. **Medium: Distinguished point check may be inefficient for large dp_bits** - **FALSE POSITIVE**

**File:** `rust/kangaroo_fast/src/lib.rs`  
**Lines:** `step` method

```rust
let distinguished = self.dp_bits == 0
    || (self.dp_bits <= 64 && (raw_words[3] >> (64 - self.dp_bits as u32)) == 0);
```

The condition `self.dp_bits <= 64` is always true since `dp_bits` is `u8` and validated to be `<= 32` in `KangarooHerd::new`. The shift is correct and efficient. Precomputing a mask would be a micro-optimization, not a bug. The finding is overstated.

### 5. **Medium: `fused_r2` may include outdated or noisy gap predictors** - **REAL**

**File:** `kangaroo_solver/ctheory.py`  
**Lines:** `fused_r2` function (line ~330)

```python
def fused_r2(n: int, *, weights: dict[str, float] | None = None) -> float:
    if weights is None:
        values: list[float] = [_r2_anchor(n)]
        ws: list[float] = [3.0]
        max_gap = (n - 1) // 2
        for gap in range(1, max_gap + 1):
            g = r2_gap(n, gap)
            if g is not None:
                values.append(g)
                ws.append(1.0 / (gap * gap))
```

Including all gaps up to `(n-1)//2` can introduce noise from distant puzzles. For n=135, that's 67 gap predictors. A fixed window (e.g., 15) or decay weight would reduce noise.

**Fix:** Limit `max_gap` to a reasonable window, e.g., `max_gap = min((n - 1) // 2, 15)`.

### 6. **Medium: `d1_histogram_prior` cache may become stale after puzzle DB updates** - **REAL**

**File:** `kangaroo_solver/pwsk_budget.py`  
**Lines:** `_cached_d1_histogram_prior` (line ~50)

```python
@lru_cache(maxsize=8)
def _cached_d1_histogram_prior(...) -> Prior:
```

The `lru_cache` does not automatically clear when the puzzle database changes. There is already a `clear_d1_histogram_cache()` function. The issue is real but the fix is to ensure it's called when needed.

### 7. **Medium: `phase3_mode` logic may misclassify some R1 values** - **REAL (but minor)**

**File:** `kangaroo_solver/ctheory.py`  
**Lines:** `phase3_mode` function (line ~500)

```python
def phase3_mode(r1: int, n: int, window: int = 7) -> str:
    span = wrapped_ct_window(r1, 0, window).span
    l2 = r1 * r1
    if l2.bit_length() <= 42 and span >= l2:
        return "d1"
    if n >= 130 or l2.bit_length() >= 50:
        return "d1"
    if span >= l2:
        return "d1"
    return "wrapped"
```

The condition `if l2.bit_length() <= 42 and span >= l2` may not correctly identify when wrapped CT is cheaper. A direct cost comparison would be more robust. However, this is a minor logic issue, not a critical bug.

### 8. **Medium: `wrapped_ewrap_covers` may be slow for large windows** - **REAL (but minor)**

**File:** `backtest_phase3_space.py`  
**Lines:** `wrapped_ewrap_covers` function (line ~50)

```python
def wrapped_ewrap_covers(k: int, r1: int, c1: int, window: int) -> tuple[bool, int | None, int | None]:
    span = wrapped_ct_window(r1, c1, window).span
    r_lo = max(1, r1 - window)
    r_hi = r1 + window
    for r in range(r_lo, r_hi + 1):
        ewrap = k - base_wrap(r, c1, r1)
        if 0 <= ewrap < span:
            return True, r, ewrap
    return False, None, None
```

Brute-force search over `r` in `[R1-W, R1+W]` can be expensive when `W` is large (e.g., 50,000). The function is used in backtests with `cap=50_000`. Using mathematical bounds could narrow the search, but this is a performance improvement, not a correctness bug.

### 9. **Medium: `export_ctheory_gpu_d1.py` may produce duplicate config filenames** - **REAL**

**File:** `export_ctheory_gpu_d1.py`  
**Lines:** `name` construction (line ~130)

```python
name = (
    f"p{puzzle}_d1_{cfg_idx:04d}_r{s['r2']}_c{s['c1']}{phase_tag}.txt"
)
```

If two slots share the same `r2` and `c1` but different `delta2`, they may collide when `d1_phase` is the same. The filename should include `delta2` or `id` to guarantee uniqueness.

**Fix:** Include `delta2` in the filename: `f"p{puzzle}_d1_{cfg_idx:04d}_r{s['r2']}_c{s['c1']}_d{s['delta2']}{phase_tag}.txt"`

### 10. **Medium: `runpod/deploy_p140_max_gpu.sh` may fail if RunPod API returns unexpected JSON** - **REAL**

**File:** `runpod/deploy_p140_max_gpu.sh`  
**Lines:** `create_pod` function (line ~80)

```bash
id=$(create_pod "$gpu" "$name")
```

And `create_pod` uses:
```bash
... | jq -r '.id'
```

If the API response lacks an `id` field, the script will break. Adding `jq -r '.id // empty'` and checking for empty output would make it more robust.

## Corrected Ranked List

### **High: Floating-point cubic root in C-Theory decomposition**
- **File:** `kangaroo_solver/ctheory.py`
- **Issue:** `decompose_level1` and `decompose_level2` use `int(k ** (1/3))` which can be off by one for large integers.
- **Fix:** Replace with `int_cbrt(k)`.

```diff
--- a/kangaroo_solver/ctheory.py
+++ b/kangaroo_solver/ctheory.py
@@ -395,7 +395,7 @@ def r1_puzzle_feasible(r1: int, k_lo: int, k_hi: int) -> bool:
 
 def decompose_level1(k: int) -> tuple[int, int, int]:
     """k = R1³ + C1·R1² + D1."""
-    r1 = int(k ** (1 / 3))
+    r1 = int_cbrt(k)
     while (r1 + 1) ** 3 <= k:
         r1 += 1
     while r1 ** 3 > k:
@@ -410,7 +410,7 @@ def reconstruct_k(r1: int, c1: int, d1: int) -> int:
 
 def decompose_level2(r1: int) -> tuple[int, int, int]:
     """R1 = R2³ + C2·R2² + Δ2."""
-    r2 = int(r1 ** (1 / 3))
+    r2 = int_cbrt(r1)
     while (r2 + 1) ** 3 <= r1:
         r2 += 1
     while r2**3 > r1:
```

### **Medium: Tame kangaroo herd size may be excessive for large widths**
- **File:** `kangaroo_solver/kangaroo.py`
- **Issue:** `_kangaroo_count` can return 128 for very large intervals, leading to many tame kangaroos on CPU.
- **Fix:** Cap `tame_kangaroos` for CPU runs.

```diff
--- a/kangaroo_solver/kangaroo.py
+++ b/kangaroo_solver/kangaroo.py
@@ -115,6 +115,7 @@ def pollard_kangaroo_fast(
     sqrt_w = max(1, int(math.isqrt(width)))
     tame_steps = min(max_wild_steps // 2, max(100_000, sqrt_w * 24))
 
     if native_available():
         return _pollard_kangaroo_native(...)
 
+    # Cap tame_kangaroos for CPU runs to avoid excessive memory usage
+    tame_kangaroos = min(tame_kangaroos, 32)
```

### **Medium: `fused_r2` may include outdated or noisy gap predictors**
- **File:** `kangaroo_solver/ctheory.py`
- **Issue:** `fused_r2` includes all gaps up to `(n-1)//2`, introducing noise.
- **Fix:** Limit max_gap to a fixed window.

```diff
--- a/kangaroo_solver/ctheory.py
+++ b/kangaroo_solver/ctheory.py
@@ -330,7 +330,8 @@ def fused_r2(
         values: list[float] = [_r2_anchor(n)]
         ws: list[float] = [3.0]
         max_gap = (n - 1) // 2
+        # Limit gap window to reduce noise from distant puzzles
+        max_gap = min(max_gap, 15)
         for gap in range(1, max_gap + 1):
             g = r2_gap(n, gap)
             if g is not None:
```

### **Medium: `d1_histogram_prior` cache may become stale after puzzle DB updates**
- **File:** `kangaroo_solver/pwsk_budget.py`
- **Issue:** `lru_cache` doesn't clear when puzzle DB changes.
- **Fix:** Document that `clear_d1_histogram_cache()` should be called before re-running analyses after DB updates. (No code change needed, but could add a note.)

### **Medium: `phase3_mode` logic may misclassify some R1 values**
- **File:** `kangaroo_solver/ctheory.py`
- **Issue:** Condition may not correctly identify when wrapped CT is cheaper.
- **Fix:** Use explicit cost comparison.

```diff
--- a/kangaroo_solver/ctheory.py
+++ b/kangaroo_solver/ctheory.py
@@ -500,11 +500,13 @@ def phase3_mode(r1: int, n: int, window: int = 7) -> str:
     span = wrapped_ct_window(r1, 0, window).span
     l2 = r1 * r1
-    if l2.bit_length() <= 42 and span >= l2:
-        return "d1"
-    if n >= 130 or l2.bit_length() >= 50:
-        return "d1"
-    if span >= l2:
-        return "d1"
+    # Use explicit cost comparison
+    d1_ops = kangaroo_ops(math.log2(l2))
+    wrapped_ops = kangaroo_ops(math.log2(span))
+    if wrapped_ops < d1_ops:
+        return "wrapped"
     return "d1"
```

### **Medium: `wrapped_ewrap_covers` may be slow for large windows**
- **File:** `backtest_phase3_space.py`
- **Issue:** Brute-force search can be expensive for large `W`.
- **Fix:** Use mathematical bounds to narrow search range. (Minor optimization)

### **Medium: `export_ctheory_gpu_d1.py` may produce duplicate config filenames**
- **File:** `export_ctheory_gpu_d1.py`
- **Issue:** Filename collision when slots share `r2` and `c1` but different `delta2`.
- **Fix:** Include `delta2` in filename.

```diff
--- a/export_ctheory_gpu_d1.py
+++ b/export_ctheory_gpu_d1.py
@@ -130,7 +130,7 @@ def main() -> int:
             phase_tag = f"_p{d1_phase}" if args.d1_preset == "two_phase_high_n" else ""
             name = (
-                f"p{puzzle}_d1_{cfg_idx:04d}_r{s['r2']}_c{s['c1']}{phase_tag}.txt"
+                f"p{puzzle}_d1_{cfg_idx:04d}_r{s['r2']}_c{s['c1']}_d{s['delta2']}{phase_tag}.txt"
             )
```

### **Medium: `runpod/deploy_p140_max_gpu.sh` may fail if RunPod API returns unexpected JSON**
- **File:** `runpod/deploy_p140_max_gpu.sh`
- **Issue:** `jq -r '.id'` without error handling.
- **Fix:** Add `jq -r '.id // empty'` and check for empty output.

```diff
--- a/runpod/deploy_p140_max_gpu.sh
+++ b/runpod/deploy_p140_max_gpu.sh
@@ -80,7 +80,10 @@ create_pod() {
     }' | rest POST /pods --data @- | jq -r '.id'
 }
 
+check_id() {
+    local id=$1
+    if [[ -z "$id" ]]; then echo "Error: missing pod id" >&2; return 1; fi
+    echo "$id"
+}
+
 list_hunt_pods() {
```

And in `scale_pods`:
```diff
@@ -115,7 +118,8 @@ scale_pods() {
   for ((i=existing; i<target; i++)); do
     name="${POD_PREFIX}-$((i+1))"
     log "Creating $name..."
-    id=$(create_pod "$gpu" "$name")
+    id=$(create_pod "$gpu" "$name" | check_id) || continue
     log "Created $id"
   done
 }
```

## Summary of False Positives
- **Finding #1:** Rust distance interpretation bug - **FALSE POSITIVE**. The code correctly reverses endianness.
- **Finding #4:** Distinguished point check inefficiency - **FALSE POSITIVE**. The condition is correct and efficient enough.
