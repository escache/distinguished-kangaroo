`distance_from_words` is **correct**.

**Mapping explanation:**

- Python’s `_distance_words` returns a 4‑tuple in **big‑endian** order:
  - `value.0` = bits 192‑255 (most significant 64‑bit word)
  - `value.1` = bits 128‑191
  - `value.2` = bits 64‑127
  - `value.3` = bits 0‑63 (least significant 64‑bit word)

- `crypto_bigint::U256::from_words` expects its argument in **little‑endian** order: the first element of the array is the least significant word.

- Therefore, to convert the big‑endian tuple into the little‑endian array required by `from_words`, the words must be reversed:
  ```rust
  U256::from_words([value.3, value.2, value.1, value.0])
  ```

**Why `[value.0, value.1, value.2, value.3]` would be wrong:**

Passing `[value.0, value.1, value.2, value.3]` would treat the most significant word (`value.0`) as the least significant word and vice‑versa. This produces a 256‑bit integer that is word‑swapped relative to the original Python value, yielding a completely different number.
