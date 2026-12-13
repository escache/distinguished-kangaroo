// Device-side ports of the weak-entropy key generation families.
//
// Every function here mirrors the corresponding `keystream(seed, 32)` in
// weak_entropy_families.py byte for byte.  That Python model is the oracle:
// its output is asserted against the real runtimes (OpenJDK 17, PHP 8.1 in
// both twist modes, glibc 2.35, libstdc++ 11, Mono 6) in
// tests/test_weak_entropy_families.py, so any disagreement here is a bug here.
//
// Only the direct-privkey families are ported — the ones where 32 PRNG bytes
// *are* the secp256k1 scalar.  BIP39 families need PBKDF2-HMAC-SHA512 x2048
// and belong in a different kernel.

#ifndef WEAK_ENTROPY_KEYSTREAMS_CUH
#define WEAK_ENTROPY_KEYSTREAMS_CUH

#include <cstdint>

#include "secp256k1_gpu.cuh"

enum FamilyId {
  FAM_JAVA_UTIL_RANDOM = 0,
  FAM_JAVA_SHA1PRNG,
  FAM_GLIBC_RAND,
  FAM_MINSTD_RAND0,
  FAM_MINSTD_RAND,
  FAM_AVR_LIBC_RAND,
  FAM_PHP_MT_RAND,
  FAM_PHP_MT_RAND_LEGACY,
  FAM_PHPCOINADDRESS_LEGACY,
  FAM_PHPCOINADDRESS_MODERN,
  FAM_V8_MWC1616,
  FAM_DOTNET_SYSTEM_RANDOM,
  FAM_SHA256_UNIX_SECONDS,
  FAM_SHA256_UNIX_MILLIS,
  FAM_COUNT
};

// --------------------------------------------------------- java.util.Random ----

HD void java_random_bytes(int64_t seed, uint8_t out[32]) {
  const uint64_t MULT = 0x5DEECE66DULL;
  const uint64_t MASK = (1ULL << 48) - 1;
  uint64_t state = ((uint64_t)seed ^ MULT) & MASK;
  for (int i = 0; i < 32; i += 4) {
    state = (state * MULT + 0xBULL) & MASK;
    uint32_t rnd = (uint32_t)(state >> 16);
    for (int b = 0; b < 4; b++) {
      out[i + b] = (uint8_t)rnd;
      rnd >>= 8;
    }
  }
}

// ----------------------------------------------------------- SUN SHA1PRNG ----

// OpenJDK SecureRandom.updateState(): signed byte addition with carry.
HD void sha1prng_update_state(uint8_t state[20], const uint8_t output[20]) {
  int32_t last = 1;
  bool changed = false;
  for (int i = 0; i < 20; i++) {
    int32_t value = (int32_t)(int8_t)state[i] + (int32_t)(int8_t)output[i] + last;
    uint8_t byte = (uint8_t)value;
    changed = changed || state[i] != byte;
    state[i] = byte;
    last = value >> 8;  // arithmetic shift, matching Python's floor semantics
  }
  if (!changed) state[0] = (uint8_t)(state[0] + 1);
}

HD void java_sha1prng_bytes(int64_t seed, uint8_t out[32]) {
  uint8_t seed_bytes[8];
  for (int i = 0; i < 8; i++) seed_bytes[i] = (uint8_t)((uint64_t)seed >> (8 * i));  // setSeed(long) is LE
  uint8_t state[20];
  sha1(seed_bytes, 8, state);
  int produced = 0;
  while (produced < 32) {
    uint8_t block[20];
    sha1(state, 20, block);
    int take = 32 - produced < 20 ? 32 - produced : 20;
    for (int i = 0; i < take; i++) out[produced + i] = block[i];
    produced += take;
    sha1prng_update_state(state, block);
  }
}

// ---------------------------------------------------------------- glibc ----

// TYPE_3 additive feedback: 31-word state extended to 34, then 310 discarded
// outputs before the first usable one.
HD void glibc_rand_bytes(int64_t seed_in, uint8_t out[32]) {
  uint32_t seed = (uint32_t)seed_in;
  if (seed == 0) seed = 1;
  uint32_t r[34];
  r[0] = seed;
  for (int i = 1; i < 31; i++) {
    uint32_t prev = r[i - 1];  // unsigned, as in the Python model: seeds >= 2^31
    uint32_t hi = prev / 127773;  // would sign-extend in real glibc, but those
    uint32_t lo = prev % 127773;  // are post-2038 clock values
    int64_t word = 16807LL * lo - 2836LL * hi;
    if (word < 0) word += 0x7fffffff;
    r[i] = (uint32_t)word;
  }
  for (int i = 0; i < 3; i++) r[31 + i] = r[i];

  uint32_t n = 34;
  for (int i = 0; i < 310; i++) {
    r[n % 34] = r[(n - 31) % 34] + r[(n - 3) % 34];
    n++;
  }
  for (int i = 0; i < 32; i++) {
    uint32_t value = r[(n - 31) % 34] + r[(n - 3) % 34];
    r[n % 34] = value;
    n++;
    out[i] = (uint8_t)((value >> 1) & 0xff);
  }
}

// -------------------------------------------------------------- Lehmer ----

HD void lehmer_bytes(int64_t seed, uint32_t mult, uint8_t out[32]) {
  uint64_t state = (uint64_t)seed % 0x7fffffffULL;
  if (state == 0) state = 1;
  for (int i = 0; i < 32; i++) {
    state = (state * mult) % 0x7fffffffULL;
    out[i] = (uint8_t)(state & 0xff);
  }
}

// ----------------------------------------------------------- PHP mt_rand ----

// Only the first PHP_MT_DRAWS outputs of the first block are ever consumed,
// and reload() writes state[i] from the *original* state[i], state[i+1] and
// state[i+397] for every i < 227.  So the 624-word state collapses to two
// 41-word windows of the seeding recurrence.
#define PHP_MT_DRAWS 41

struct PhpMt {
  uint32_t head[PHP_MT_DRAWS];  // original state[0 .. 40]
  uint32_t tail[PHP_MT_DRAWS];  // original state[397 .. 437]
  int index;
  bool legacy;  // pre-7.1 twist: loBit(u) instead of loBit(v)
};

HD void php_mt_init(PhpMt *rng, int64_t seed, bool legacy) {
  uint32_t prev = (uint32_t)seed;
  rng->head[0] = prev;
  for (uint32_t i = 1; i <= 397 + PHP_MT_DRAWS - 1; i++) {
    prev = 1812433253u * (prev ^ (prev >> 30)) + i;
    if (i < PHP_MT_DRAWS) rng->head[i] = prev;
    if (i >= 397) rng->tail[i - 397] = prev;
  }
  rng->index = 0;
  rng->legacy = legacy;
}

HD uint32_t php_mt_next_u32(PhpMt *rng) {
  int i = rng->index++;
  if (i >= PHP_MT_DRAWS - 1) return 0;  // unreachable: see php_mt_exhausted()
  uint32_t u = rng->head[i], v = rng->head[i + 1];
  uint32_t mixed = (u & 0x80000000u) | (v & 0x7fffffffu);
  uint32_t lo_bit = (rng->legacy ? u : v) & 1u;
  uint32_t y = rng->tail[i] ^ (mixed >> 1) ^ (lo_bit ? 0x9908b0dfu : 0u);
  y ^= y >> 11;
  y ^= (y << 7) & 0x9d2c5680u;
  y ^= (y << 15) & 0xefc60000u;
  y ^= y >> 18;
  return y;
}

HD bool php_mt_exhausted(const PhpMt *rng) { return rng->index >= PHP_MT_DRAWS - 1; }

// mt_rand($lo, $hi).  Pre-7.1 scales php_mt_rand()>>1 with a float
// (RAND_RANGE_BADSCALING); 7.1+ uses a power-of-two mask or a rejection loop.
// The float scaling is exact in integer arithmetic: umax and the 31-bit draw
// multiply to at most 2^39, so floor(umax * r / 2^31) == int(umax * r / 2^31).
HD uint32_t php_mt_rand_range(PhpMt *rng, uint32_t umax) {
  if (rng->legacy) {
    uint64_t r = php_mt_next_u32(rng) >> 1;
    return (uint32_t)(((uint64_t)(umax + 1) * r) >> 31);
  }
  if (umax == 0xffffffffu) return php_mt_next_u32(rng);
  uint32_t span = umax + 1;
  if ((span & (span - 1)) == 0) return php_mt_next_u32(rng) & (span - 1);
  uint32_t limit = 0xffffffffu - (0xffffffffu % span) - 1;
  uint32_t result = php_mt_next_u32(rng);
  while (result > limit && !php_mt_exhausted(rng)) result = php_mt_next_u32(rng);
  return result % span;
}

// `for (...) $out .= chr(mt_rand(0, 255));`
HD bool php_mt_rand_bytes(int64_t seed, bool legacy, uint8_t out[32]) {
  PhpMt rng;
  php_mt_init(&rng, seed, legacy);
  for (int i = 0; i < 32; i++) out[i] = (uint8_t)php_mt_rand_range(&rng, 255);
  return !php_mt_exhausted(&rng);
}

// PHPCoinAddress create_key_pair(): `chr(mt_rand(0, $i ? 0xff : 0xfe))`.
HD bool phpcoinaddress_bytes(int64_t seed, bool legacy, uint8_t out[32]) {
  PhpMt rng;
  php_mt_init(&rng, seed, legacy);
  for (int i = 0; i < 32; i++) out[i] = (uint8_t)php_mt_rand_range(&rng, i ? 0xff : 0xfe);
  return !php_mt_exhausted(&rng);
}

// ------------------------------------------------------------- V8 MWC1616 ----

HD void v8_mwc1616_bytes(int64_t seed, uint8_t out[32]) {
  uint32_t state0 = (uint32_t)seed;
  if (state0 == 0) state0 = 1;
  uint32_t state1 = (uint32_t)((uint64_t)seed >> 32);
  if (state1 == 0) state1 = 0x9e3779b9u;
  for (int i = 0; i < 32; i++) {
    state0 = 18030u * (state0 & 0xffffu) + (state0 >> 16);
    state1 = 30903u * (state1 & 0xffffu) + (state1 >> 16);
    uint32_t random = ((state0 << 14) + (state1 & 0x3ffffu)) & 0x3fffffffu;
    out[i] = (uint8_t)(random >> 22);  // int(random / 2^30 * 256)
  }
}

// ------------------------------------------------------ .NET System.Random ----

HD int32_t dotnet_i32(int64_t value) { return (int32_t)(uint32_t)(uint64_t)value; }

// Knuth subtractive.  The seed_array init overflows int32 for many seeds, and
// the wrap has to be emulated exactly — a kernel can be right on seed 42 and
// wrong on 1690000000.
HD void dotnet_random_bytes(int64_t seed, uint8_t out[32]) {
  const int32_t MBIG = 0x7fffffff;
  int32_t seed_array[56];
  for (int i = 0; i < 56; i++) seed_array[i] = 0;
  int64_t subtraction = seed == -(int64_t)2147483648LL ? MBIG : (seed < 0 ? -seed : seed);
  int32_t mj = dotnet_i32(161803398LL - subtraction);
  seed_array[55] = mj;
  int32_t mk = 1;
  for (int i = 1; i < 55; i++) {
    int ii = (21 * i) % 55;
    seed_array[ii] = mk;
    mk = dotnet_i32((int64_t)mj - mk);
    if (mk < 0) mk += MBIG;
    mj = seed_array[ii];
  }
  for (int k = 1; k < 5; k++) {
    for (int i = 1; i < 56; i++) {
      seed_array[i] = dotnet_i32((int64_t)seed_array[i] - seed_array[1 + (i + 30) % 55]);
      if (seed_array[i] < 0) seed_array[i] += MBIG;
    }
  }

  int inext = 0, inextp = 21;
  for (int i = 0; i < 32; i++) {
    inext = inext + 1 >= 56 ? 1 : inext + 1;
    inextp = inextp + 1 >= 56 ? 1 : inextp + 1;
    int32_t value = dotnet_i32((int64_t)seed_array[inext] - seed_array[inextp]);
    if (value == MBIG) value -= 1;
    if (value < 0) value += MBIG;
    seed_array[inext] = value;
    out[i] = (uint8_t)(value % 256);
  }
}

// ------------------------------------------------ sha256 of a decimal clock ----

HD void sha256_decimal_bytes(int64_t value, uint8_t out[32]) {
  uint8_t text[24];
  int len = 0;
  if (value == 0) {
    text[len++] = '0';
  } else {
    uint64_t v = (uint64_t)(value < 0 ? -value : value);
    uint8_t digits[20];
    int n = 0;
    while (v) {
      digits[n++] = (uint8_t)('0' + (v % 10));
      v /= 10;
    }
    if (value < 0) text[len++] = '-';
    while (n) text[len++] = digits[--n];
  }
  sha256(text, (uint32_t)len, out);
}

// -------------------------------------------------------------- dispatch ----

// Returns false when the family cannot produce a key for this seed.
HD bool family_keystream(int family, int64_t seed, uint8_t out[32]) {
  switch (family) {
    case FAM_JAVA_UTIL_RANDOM:
      java_random_bytes(seed, out);
      return true;
    case FAM_JAVA_SHA1PRNG:
      java_sha1prng_bytes(seed, out);
      return true;
    case FAM_GLIBC_RAND:
      glibc_rand_bytes(seed, out);
      return true;
    case FAM_MINSTD_RAND0:
    case FAM_AVR_LIBC_RAND:
      lehmer_bytes(seed, 16807, out);
      return true;
    case FAM_MINSTD_RAND:
      lehmer_bytes(seed, 48271, out);
      return true;
    case FAM_PHP_MT_RAND:
      return php_mt_rand_bytes(seed, false, out);
    case FAM_PHP_MT_RAND_LEGACY:
      return php_mt_rand_bytes(seed, true, out);
    case FAM_PHPCOINADDRESS_LEGACY:
      return phpcoinaddress_bytes(seed, true, out);
    case FAM_PHPCOINADDRESS_MODERN:
      return phpcoinaddress_bytes(seed, false, out);
    case FAM_V8_MWC1616:
      v8_mwc1616_bytes(seed, out);
      return true;
    case FAM_DOTNET_SYSTEM_RANDOM:
      dotnet_random_bytes(seed, out);
      return true;
    case FAM_SHA256_UNIX_SECONDS:
    case FAM_SHA256_UNIX_MILLIS:
      sha256_decimal_bytes(seed, out);
      return true;
    default:
      return false;
  }
}

static const char *const FAMILY_NAMES[FAM_COUNT] = {
    "java_util_random",      "java_sha1prng",        "glibc_rand",
    "minstd_rand0",          "minstd_rand",          "avr_libc_rand",
    "php_mt_rand",           "php_mt_rand_legacy",   "phpcoinaddress_legacy",
    "phpcoinaddress_modern", "v8_mwc1616",           "dotnet_system_random",
    "sha256_unix_seconds",   "sha256_unix_millis"};

inline int family_by_name(const char *name) {
  for (int i = 0; i < FAM_COUNT; i++)
    if (strcmp(name, FAMILY_NAMES[i]) == 0) return i;
  return -1;
}

#endif  // WEAK_ENTROPY_KEYSTREAMS_CUH
