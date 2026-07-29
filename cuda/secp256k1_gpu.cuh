// secp256k1 scalar multiplication and hash160, shared by the CUDA scanners.
//
// Extracted from rust/profanity_scan/cuda/profanity_cuda.cu so a second
// keyspace scanner can reuse the field arithmetic, the fixed-base comb and the
// index lookup without duplicating them.  Compiles under nvcc for device code
// and under a plain C++ compiler for the host-side validation harness.

#ifndef SECP256K1_GPU_CUH
#define SECP256K1_GPU_CUH

#ifdef __CUDACC__
#include <cuda_runtime.h>
#define HD __host__ __device__ __forceinline__
#else
#define HD inline
#endif

#include <algorithm>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>

// ---------------------------------------------------------------- field ----
// p = 2^256 - 0x1000003d1

struct fe {
  uint64_t v[4];
};

#ifdef __CUDACC__
__device__ __constant__ uint64_t D_P[4] = {0xfffffffefffffc2fULL, 0xffffffffffffffffULL,
                                           0xffffffffffffffffULL, 0xffffffffffffffffULL};
#endif
static const uint64_t H_P[4] = {0xfffffffefffffc2fULL, 0xffffffffffffffffULL,
                                0xffffffffffffffffULL, 0xffffffffffffffffULL};

HD const uint64_t *prime_limbs() {
#ifdef __CUDA_ARCH__
  return D_P;
#else
  return H_P;
#endif
}

HD bool fe_is_zero(const fe *a) { return (a->v[0] | a->v[1] | a->v[2] | a->v[3]) == 0; }

HD bool fe_eq(const fe *a, const fe *b) {
  return a->v[0] == b->v[0] && a->v[1] == b->v[1] && a->v[2] == b->v[2] && a->v[3] == b->v[3];
}

HD void fe_set_u64(fe *r, uint64_t x) {
  r->v[0] = x;
  r->v[1] = r->v[2] = r->v[3] = 0;
}

HD bool fe_ge_p(const fe *a) {
  const uint64_t *p = prime_limbs();
  for (int i = 3; i >= 0; i--) {
    if (a->v[i] > p[i]) return true;
    if (a->v[i] < p[i]) return false;
  }
  return true;
}

HD void fe_sub_p(fe *a) {
  const uint64_t *p = prime_limbs();
  unsigned __int128 borrow = 0;
  for (int i = 0; i < 4; i++) {
    unsigned __int128 cur = (unsigned __int128)a->v[i] - p[i] - borrow;
    a->v[i] = (uint64_t)cur;
    borrow = (cur >> 64) & 1;
  }
}

HD void fe_cond_sub_p(fe *a) {
  if (fe_ge_p(a)) fe_sub_p(a);
}

HD void fe_add(fe *r, const fe *a, const fe *b) {
  unsigned __int128 acc = 0;
  for (int i = 0; i < 4; i++) {
    acc += (unsigned __int128)a->v[i] + b->v[i];
    r->v[i] = (uint64_t)acc;
    acc >>= 64;
  }
  if ((uint64_t)acc) {
    // 2^256 == 0x1000003d1 (mod p)
    unsigned __int128 c = (unsigned __int128)r->v[0] + 0x1000003d1ULL;
    r->v[0] = (uint64_t)c;
    c >>= 64;
    for (int i = 1; i < 4 && c; i++) {
      c += r->v[i];
      r->v[i] = (uint64_t)c;
      c >>= 64;
    }
  }
  fe_cond_sub_p(r);
}

HD void fe_sub(fe *r, const fe *a, const fe *b) {
  unsigned __int128 borrow = 0;
  for (int i = 0; i < 4; i++) {
    unsigned __int128 cur = (unsigned __int128)a->v[i] - b->v[i] - borrow;
    r->v[i] = (uint64_t)cur;
    borrow = (cur >> 64) & 1;
  }
  if (borrow) {
    const uint64_t *p = prime_limbs();
    unsigned __int128 acc = 0;
    for (int i = 0; i < 4; i++) {
      acc += (unsigned __int128)r->v[i] + p[i];
      r->v[i] = (uint64_t)acc;
      acc >>= 64;
    }
  }
}

HD void fe_reduce512(const uint64_t t[8], fe *r) {
  const uint64_t C = 0x1000003d1ULL;
  uint64_t a[4];
  unsigned __int128 acc = 0;
  for (int i = 0; i < 4; i++) {
    acc += (unsigned __int128)t[i] + (unsigned __int128)t[i + 4] * C;
    a[i] = (uint64_t)acc;
    acc >>= 64;
  }
  uint64_t hi = (uint64_t)acc;

  acc = (unsigned __int128)a[0] + (unsigned __int128)hi * C;
  a[0] = (uint64_t)acc;
  acc >>= 64;
  for (int i = 1; i < 4; i++) {
    acc += a[i];
    a[i] = (uint64_t)acc;
    acc >>= 64;
  }
  if ((uint64_t)acc) {
    unsigned __int128 c = (unsigned __int128)a[0] + C;
    a[0] = (uint64_t)c;
    c >>= 64;
    for (int i = 1; i < 4 && c; i++) {
      c += a[i];
      a[i] = (uint64_t)c;
      c >>= 64;
    }
  }
  r->v[0] = a[0];
  r->v[1] = a[1];
  r->v[2] = a[2];
  r->v[3] = a[3];
  fe_cond_sub_p(r);
}

HD void fe_mul(fe *r, const fe *a, const fe *b) {
  uint64_t t[8] = {0, 0, 0, 0, 0, 0, 0, 0};
  for (int i = 0; i < 4; i++) {
    unsigned __int128 carry = 0;
    for (int j = 0; j < 4; j++) {
      unsigned __int128 cur = (unsigned __int128)t[i + j] + (unsigned __int128)a->v[i] * b->v[j] + carry;
      t[i + j] = (uint64_t)cur;
      carry = cur >> 64;
    }
    for (int k = i + 4; k < 8 && carry; k++) {
      unsigned __int128 cur = (unsigned __int128)t[k] + carry;
      t[k] = (uint64_t)cur;
      carry = cur >> 64;
    }
  }
  fe_reduce512(t, r);
}

HD void fe_sqr(fe *r, const fe *a) { fe_mul(r, a, a); }

HD void fe_mul_small(fe *r, const fe *a, uint32_t n) {
  fe acc = *a;
  fe out;
  fe_set_u64(&out, 0);
  while (n) {
    if (n & 1) fe_add(&out, &out, &acc);
    fe_add(&acc, &acc, &acc);
    n >>= 1;
  }
  *r = out;
}

// r = a^(p-2) mod p
HD void fe_inv(fe *r, const fe *a) {
  static const uint64_t E[4] = {0xfffffffefffffc2dULL, 0xffffffffffffffffULL, 0xffffffffffffffffULL,
                                0xffffffffffffffffULL};
  fe result;
  fe_set_u64(&result, 1);
  fe base = *a;
  for (int i = 0; i < 256; i++) {
    if ((E[i >> 6] >> (i & 63)) & 1) fe_mul(&result, &result, &base);
    fe_sqr(&base, &base);
  }
  *r = result;
}

// ------------------------------------------------------------------- ec ----

struct affine {
  fe x, y;
};

struct jacobian {
  fe X, Y, Z;
};

HD bool j_is_inf(const jacobian *p) { return fe_is_zero(&p->Z); }

HD void j_double(jacobian *r, const jacobian *p) {
  if (j_is_inf(p) || fe_is_zero(&p->Y)) {
    fe_set_u64(&r->X, 1);
    fe_set_u64(&r->Y, 1);
    fe_set_u64(&r->Z, 0);
    return;
  }
  fe A, B, C, D, E, F, t0, t1;
  fe_sqr(&A, &p->X);
  fe_sqr(&B, &p->Y);
  fe_sqr(&C, &B);
  fe_add(&t0, &p->X, &B);
  fe_sqr(&t0, &t0);
  fe_sub(&t0, &t0, &A);
  fe_sub(&t0, &t0, &C);
  fe_add(&D, &t0, &t0);
  fe_mul_small(&E, &A, 3);
  fe_sqr(&F, &E);
  fe_add(&t1, &D, &D);
  fe_sub(&t0, &F, &t1);  // X3
  fe X3 = t0;
  fe_sub(&t1, &D, &X3);
  fe_mul(&t1, &E, &t1);
  fe_mul_small(&t0, &C, 8);
  fe_sub(&r->Y, &t1, &t0);
  fe_mul(&t0, &p->Y, &p->Z);
  fe_add(&r->Z, &t0, &t0);
  r->X = X3;
}

// Jacobian += affine (madd-2007-bl)
HD void j_add_affine(jacobian *r, const affine *q) {
  if (fe_is_zero(&q->x) && fe_is_zero(&q->y)) return;
  if (j_is_inf(r)) {
    r->X = q->x;
    r->Y = q->y;
    fe_set_u64(&r->Z, 1);
    return;
  }
  fe Z1Z1, U2, S2, H, R, HH, I, J, V, t0, t1;
  fe_sqr(&Z1Z1, &r->Z);
  fe_mul(&U2, &q->x, &Z1Z1);
  fe_mul(&S2, &q->y, &r->Z);
  fe_mul(&S2, &S2, &Z1Z1);
  fe_sub(&H, &U2, &r->X);
  fe_sub(&R, &S2, &r->Y);
  if (fe_is_zero(&H)) {
    if (fe_is_zero(&R)) {
      jacobian d;
      j_double(&d, r);
      *r = d;
    } else {
      fe_set_u64(&r->X, 1);
      fe_set_u64(&r->Y, 1);
      fe_set_u64(&r->Z, 0);
    }
    return;
  }
  fe_add(&R, &R, &R);
  fe_sqr(&HH, &H);
  fe_mul_small(&I, &HH, 4);
  fe_mul(&J, &H, &I);
  fe_mul(&V, &r->X, &I);
  fe_sqr(&t0, &R);
  fe_sub(&t0, &t0, &J);
  fe_add(&t1, &V, &V);
  fe_sub(&t0, &t0, &t1);  // X3
  fe X3 = t0;
  fe_sub(&t1, &V, &X3);
  fe_mul(&t1, &R, &t1);
  fe_mul(&t0, &r->Y, &J);
  fe_add(&t0, &t0, &t0);
  fe_sub(&r->Y, &t1, &t0);
  fe_add(&t0, &r->Z, &H);
  fe_sqr(&t0, &t0);
  fe_sub(&t0, &t0, &Z1Z1);
  fe_sub(&r->Z, &t0, &HH);
  r->X = X3;
}

HD void j_to_affine(affine *r, const jacobian *p) {
  if (j_is_inf(p)) {
    fe_set_u64(&r->x, 0);
    fe_set_u64(&r->y, 0);
    return;
  }
  fe zinv, zinv2, zinv3;
  fe_inv(&zinv, &p->Z);
  fe_sqr(&zinv2, &zinv);
  fe_mul(&zinv3, &zinv2, &zinv);
  fe_mul(&r->x, &p->X, &zinv2);
  fe_mul(&r->y, &p->Y, &zinv3);
}

// tbl holds 32 windows of 255 affine points: tbl[w * 255 + (d - 1)] = d * 256^w * G
HD void scalar_mul_g(jacobian *r, const uint8_t k[32], const affine *tbl) {
  fe_set_u64(&r->X, 1);
  fe_set_u64(&r->Y, 1);
  fe_set_u64(&r->Z, 0);
  for (int w = 0; w < 32; w++) {
    uint32_t d = k[31 - w];
    if (d) j_add_affine(r, &tbl[w * 255 + (d - 1)]);
  }
}

// ---------------------------------------------------------------- hashes ----

#ifdef __CUDACC__
__device__ __constant__ uint32_t D_K256[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
#endif
static const uint32_t H_K256[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};

HD uint32_t rotr32(uint32_t x, int n) { return (x >> n) | (x << (32 - n)); }
HD uint32_t rotl32(uint32_t x, int n) { return (x << n) | (x >> (32 - n)); }

HD void sha256(const uint8_t *msg, uint32_t len, uint8_t out[32]) {
  const uint32_t *K =
#ifdef __CUDA_ARCH__
      D_K256;
#else
      H_K256;
#endif
  uint32_t h[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
                   0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
  uint8_t block[128];
  uint32_t total = len;
  uint32_t padded = ((len + 9 + 63) / 64) * 64;  // <= 128 for our inputs
  for (uint32_t i = 0; i < padded; i++) block[i] = 0;
  for (uint32_t i = 0; i < len; i++) block[i] = msg[i];
  block[len] = 0x80;
  uint64_t bits = (uint64_t)total * 8;
  for (int i = 0; i < 8; i++) block[padded - 1 - i] = (uint8_t)(bits >> (8 * i));

  for (uint32_t off = 0; off < padded; off += 64) {
    uint32_t w[64];
    for (int i = 0; i < 16; i++) {
      w[i] = ((uint32_t)block[off + 4 * i] << 24) | ((uint32_t)block[off + 4 * i + 1] << 16) |
             ((uint32_t)block[off + 4 * i + 2] << 8) | (uint32_t)block[off + 4 * i + 3];
    }
    for (int i = 16; i < 64; i++) {
      uint32_t s0 = rotr32(w[i - 15], 7) ^ rotr32(w[i - 15], 18) ^ (w[i - 15] >> 3);
      uint32_t s1 = rotr32(w[i - 2], 17) ^ rotr32(w[i - 2], 19) ^ (w[i - 2] >> 10);
      w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint32_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], hh = h[7];
    for (int i = 0; i < 64; i++) {
      uint32_t S1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
      uint32_t ch = (e & f) ^ ((~e) & g);
      uint32_t t1 = hh + S1 + ch + K[i] + w[i];
      uint32_t S0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
      uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
      uint32_t t2 = S0 + maj;
      hh = g;
      g = f;
      f = e;
      e = d + t1;
      d = c;
      c = b;
      b = a;
      a = t1 + t2;
    }
    h[0] += a;
    h[1] += b;
    h[2] += c;
    h[3] += d;
    h[4] += e;
    h[5] += f;
    h[6] += g;
    h[7] += hh;
  }
  for (int i = 0; i < 8; i++) {
    out[4 * i] = (uint8_t)(h[i] >> 24);
    out[4 * i + 1] = (uint8_t)(h[i] >> 16);
    out[4 * i + 2] = (uint8_t)(h[i] >> 8);
    out[4 * i + 3] = (uint8_t)h[i];
  }
}

HD uint32_t rmd_f(int j, uint32_t x, uint32_t y, uint32_t z) {
  if (j < 16) return x ^ y ^ z;
  if (j < 32) return (x & y) | (~x & z);
  if (j < 48) return (x | ~y) ^ z;
  if (j < 64) return (x & z) | (y & ~z);
  return x ^ (y | ~z);
}

// RIPEMD-160 of a 32-byte message (single block).
HD void ripemd160_32(const uint8_t msg[32], uint8_t out[20]) {
  static const uint8_t R1[80] = {0,  1,  2,  3,  4,  5,  6,  7,  8,  9,  10, 11, 12, 13, 14, 15,
                                 7,  4,  13, 1,  10, 6,  15, 3,  12, 0,  9,  5,  2,  14, 11, 8,
                                 3,  10, 14, 4,  9,  15, 8,  1,  2,  7,  0,  6,  13, 11, 5,  12,
                                 1,  9,  11, 10, 0,  8,  12, 4,  13, 3,  7,  15, 14, 5,  6,  2,
                                 4,  0,  5,  9,  7,  12, 2,  10, 14, 1,  3,  8,  11, 6,  15, 13};
  static const uint8_t R2[80] = {5,  14, 7,  0,  9,  2,  11, 4,  13, 6,  15, 8,  1,  10, 3,  12,
                                 6,  11, 3,  7,  0,  13, 5,  10, 14, 15, 8,  12, 4,  9,  1,  2,
                                 15, 5,  1,  3,  7,  14, 6,  9,  11, 8,  12, 2,  10, 0,  4,  13,
                                 8,  6,  4,  1,  3,  11, 15, 0,  5,  12, 2,  13, 9,  7,  10, 14,
                                 12, 15, 10, 4,  1,  5,  8,  7,  6,  2,  13, 14, 0,  3,  9,  11};
  static const uint8_t S1[80] = {11, 14, 15, 12, 5,  8,  7,  9,  11, 13, 14, 15, 6,  7,  9,  8,
                                 7,  6,  8,  13, 11, 9,  7,  15, 7,  12, 15, 9,  11, 7,  13, 12,
                                 11, 13, 6,  7,  14, 9,  13, 15, 14, 8,  13, 6,  5,  12, 7,  5,
                                 11, 12, 14, 15, 14, 15, 9,  8,  9,  14, 5,  6,  8,  6,  5,  12,
                                 9,  15, 5,  11, 6,  8,  13, 12, 5,  12, 13, 14, 11, 8,  5,  6};
  static const uint8_t S2[80] = {8,  9,  9,  11, 13, 15, 15, 5,  7,  7,  8,  11, 14, 14, 12, 6,
                                 9,  13, 15, 7,  12, 8,  9,  11, 7,  7,  12, 7,  6,  15, 13, 11,
                                 9,  7,  15, 11, 8,  6,  6,  14, 12, 13, 5,  14, 13, 13, 7,  5,
                                 15, 5,  8,  11, 14, 14, 6,  14, 6,  9,  12, 9,  12, 5,  15, 8,
                                 8,  5,  12, 9,  12, 5,  14, 6,  8,  13, 6,  5,  15, 13, 11, 11};
  static const uint32_t KK1[5] = {0x00000000, 0x5a827999, 0x6ed9eba1, 0x8f1bbcdc, 0xa953fd4e};
  static const uint32_t KK2[5] = {0x50a28be6, 0x5c4dd124, 0x6d703ef3, 0x7a6d76e9, 0x00000000};

  uint32_t x[16];
  uint8_t block[64];
  for (int i = 0; i < 64; i++) block[i] = 0;
  for (int i = 0; i < 32; i++) block[i] = msg[i];
  block[32] = 0x80;
  uint64_t bits = 32 * 8;
  for (int i = 0; i < 8; i++) block[56 + i] = (uint8_t)(bits >> (8 * i));
  for (int i = 0; i < 16; i++) {
    x[i] = (uint32_t)block[4 * i] | ((uint32_t)block[4 * i + 1] << 8) |
           ((uint32_t)block[4 * i + 2] << 16) | ((uint32_t)block[4 * i + 3] << 24);
  }

  uint32_t h0 = 0x67452301, h1 = 0xefcdab89, h2 = 0x98badcfe, h3 = 0x10325476, h4 = 0xc3d2e1f0;
  uint32_t a1 = h0, b1 = h1, c1 = h2, d1 = h3, e1 = h4;
  uint32_t a2 = h0, b2 = h1, c2 = h2, d2 = h3, e2 = h4;
  for (int j = 0; j < 80; j++) {
    uint32_t t = rotl32(a1 + rmd_f(j, b1, c1, d1) + x[R1[j]] + KK1[j / 16], S1[j]) + e1;
    a1 = e1;
    e1 = d1;
    d1 = rotl32(c1, 10);
    c1 = b1;
    b1 = t;
    t = rotl32(a2 + rmd_f(79 - j, b2, c2, d2) + x[R2[j]] + KK2[j / 16], S2[j]) + e2;
    a2 = e2;
    e2 = d2;
    d2 = rotl32(c2, 10);
    c2 = b2;
    b2 = t;
  }
  uint32_t t = h1 + c1 + d2;
  h1 = h2 + d1 + e2;
  h2 = h3 + e1 + a2;
  h3 = h4 + a1 + b2;
  h4 = h0 + b1 + c2;
  h0 = t;
  uint32_t hs[5] = {h0, h1, h2, h3, h4};
  for (int i = 0; i < 5; i++) {
    out[4 * i] = (uint8_t)hs[i];
    out[4 * i + 1] = (uint8_t)(hs[i] >> 8);
    out[4 * i + 2] = (uint8_t)(hs[i] >> 16);
    out[4 * i + 3] = (uint8_t)(hs[i] >> 24);
  }
}

HD void hash160(const uint8_t *msg, uint32_t len, uint8_t out[20]) {
  uint8_t sha[32];
  sha256(msg, len, sha);
  ripemd160_32(sha, out);
}

// ------------------------------------------------------------------ sha1 ----

HD void sha1(const uint8_t *msg, uint32_t len, uint8_t out[20]) {
  uint32_t h[5] = {0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476, 0xc3d2e1f0};
  uint8_t block[128];
  uint32_t padded = ((len + 9 + 63) / 64) * 64;  // <= 128 for our inputs
  for (uint32_t i = 0; i < padded; i++) block[i] = 0;
  for (uint32_t i = 0; i < len; i++) block[i] = msg[i];
  block[len] = 0x80;
  uint64_t bits = (uint64_t)len * 8;
  for (int i = 0; i < 8; i++) block[padded - 1 - i] = (uint8_t)(bits >> (8 * i));

  for (uint32_t off = 0; off < padded; off += 64) {
    uint32_t w[80];
    for (int i = 0; i < 16; i++) {
      w[i] = ((uint32_t)block[off + 4 * i] << 24) | ((uint32_t)block[off + 4 * i + 1] << 16) |
             ((uint32_t)block[off + 4 * i + 2] << 8) | (uint32_t)block[off + 4 * i + 3];
    }
    for (int i = 16; i < 80; i++) w[i] = rotl32(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1);
    uint32_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4];
    for (int i = 0; i < 80; i++) {
      uint32_t f, k;
      if (i < 20) {
        f = (b & c) | (~b & d);
        k = 0x5a827999;
      } else if (i < 40) {
        f = b ^ c ^ d;
        k = 0x6ed9eba1;
      } else if (i < 60) {
        f = (b & c) | (b & d) | (c & d);
        k = 0x8f1bbcdc;
      } else {
        f = b ^ c ^ d;
        k = 0xca62c1d6;
      }
      uint32_t t = rotl32(a, 5) + f + e + k + w[i];
      e = d;
      d = c;
      c = rotl32(b, 30);
      b = a;
      a = t;
    }
    h[0] += a;
    h[1] += b;
    h[2] += c;
    h[3] += d;
    h[4] += e;
  }
  for (int i = 0; i < 5; i++) {
    out[4 * i] = (uint8_t)(h[i] >> 24);
    out[4 * i + 1] = (uint8_t)(h[i] >> 16);
    out[4 * i + 2] = (uint8_t)(h[i] >> 8);
    out[4 * i + 3] = (uint8_t)h[i];
  }
}

// ----------------------------------------------------------- key validity ----

#ifdef __CUDACC__
__device__ __constant__ uint8_t D_N[32] = {0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
                                           0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xfe,
                                           0xba, 0xae, 0xdc, 0xe6, 0xaf, 0x48, 0xa0, 0x3b,
                                           0xbf, 0xd2, 0x5e, 0x8c, 0xd0, 0x36, 0x41, 0x41};
#endif
static const uint8_t H_N[32] = {0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
                                0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xfe,
                                0xba, 0xae, 0xdc, 0xe6, 0xaf, 0x48, 0xa0, 0x3b,
                                0xbf, 0xd2, 0x5e, 0x8c, 0xd0, 0x36, 0x41, 0x41};

// candidate_privkey(): a key is usable only when 0 < key < n.
HD bool key_in_range(const uint8_t key[32]) {
  const uint8_t *n =
#ifdef __CUDA_ARCH__
      D_N;
#else
      H_N;
#endif
  uint8_t nonzero = 0;
  for (int i = 0; i < 32; i++) nonzero |= key[i];
  if (!nonzero) return false;
  for (int i = 0; i < 32; i++) {
    if (key[i] > n[i]) return false;
    if (key[i] < n[i]) return true;
  }
  return false;
}

// ------------------------------------------------------------- key -> h160 ----

// The three distinct hash160s a key can be published under: compressed P2PKH
// (which is also the P2WPKH witness program), uncompressed P2PKH, and
// P2SH-P2WPKH.
HD void key_hash160s(const uint8_t key[32], const affine *tbl, uint8_t comp_h[20],
                     uint8_t uncomp_h[20], uint8_t p2sh_h[20], uint32_t variant_mask) {
  jacobian j;
  scalar_mul_g(&j, key, tbl);
  affine p;
  j_to_affine(&p, &j);

  uint8_t xb[32], yb[32];
  for (int i = 0; i < 4; i++) {
    for (int b = 0; b < 8; b++) {
      xb[i * 8 + b] = (uint8_t)(p.x.v[3 - i] >> (56 - 8 * b));
      yb[i * 8 + b] = (uint8_t)(p.y.v[3 - i] >> (56 - 8 * b));
    }
  }

  uint8_t buf[65];
  if (variant_mask & 5u) {  // compressed feeds both P2PKH/P2WPKH and P2SH
    buf[0] = (p.y.v[0] & 1) ? 0x03 : 0x02;
    for (int i = 0; i < 32; i++) buf[1 + i] = xb[i];
    hash160(buf, 33, comp_h);
  }
  if (variant_mask & 2u) {
    buf[0] = 0x04;
    for (int i = 0; i < 32; i++) buf[1 + i] = xb[i];
    for (int i = 0; i < 32; i++) buf[33 + i] = yb[i];
    hash160(buf, 65, uncomp_h);
  }
  if (variant_mask & 4u) {
    uint8_t redeem[22];
    redeem[0] = 0x00;
    redeem[1] = 0x14;
    for (int i = 0; i < 20; i++) redeem[2 + i] = comp_h[i];
    hash160(redeem, 22, p2sh_h);
  }
}

// ----------------------------------------------------------------- index ----

#ifdef __CUDACC__
__device__ __forceinline__ bool bloom_probe(const uint32_t *bloom, uint64_t mask, const uint8_t h[20]) {
  uint64_t a = 0, b = 0;
  for (int i = 0; i < 8; i++) a |= (uint64_t)h[i] << (8 * i);
  for (int i = 0; i < 8; i++) b |= (uint64_t)h[i + 8] << (8 * i);
  b |= 1;
  for (int i = 0; i < 4; i++) {
    uint64_t bit = (a + b * (uint64_t)i) & mask;
    if (!((bloom[bit >> 5] >> (bit & 31)) & 1u)) return false;
  }
  return true;
}

__device__ __forceinline__ bool index_contains(const uint8_t *records, uint64_t count, const uint8_t h[20]) {
  uint64_t lo = 0, hi = count;
  while (lo < hi) {
    uint64_t mid = (lo + hi) >> 1;
    const uint8_t *rec = records + mid * 20;
    int cmp = 0;
    for (int i = 0; i < 20; i++) {
      if (rec[i] != h[i]) {
        cmp = rec[i] < h[i] ? -1 : 1;
        break;
      }
    }
    if (cmp == 0) return true;
    if (cmp < 0)
      lo = mid + 1;
    else
      hi = mid;
  }
  return false;
}
#endif  // __CUDACC__

// ------------------------------------------------------------ host helpers ----

// tbl[w * 255 + (d - 1)] = d * 256^w * G
inline std::vector<affine> build_table() {
  affine g;
  g.x.v[0] = 0x59f2815b16f81798ULL;
  g.x.v[1] = 0x029bfcdb2dce28d9ULL;
  g.x.v[2] = 0x55a06295ce870b07ULL;
  g.x.v[3] = 0x79be667ef9dcbbacULL;
  g.y.v[0] = 0x9c47d08ffb10d4b8ULL;
  g.y.v[1] = 0xfd17b448a6855419ULL;
  g.y.v[2] = 0x5da4fbfc0e1108a8ULL;
  g.y.v[3] = 0x483ada7726a3c465ULL;

  std::vector<affine> tbl((size_t)32 * 255);
  jacobian base;
  base.X = g.x;
  base.Y = g.y;
  fe_set_u64(&base.Z, 1);

  for (int w = 0; w < 32; w++) {
    affine base_aff;
    j_to_affine(&base_aff, &base);
    jacobian acc;
    acc.X = base_aff.x;
    acc.Y = base_aff.y;
    fe_set_u64(&acc.Z, 1);
    for (int d = 1; d <= 255; d++) {
      affine a;
      j_to_affine(&a, &acc);
      tbl[(size_t)w * 255 + (d - 1)] = a;
      if (d < 255) j_add_affine(&acc, &base_aff);
    }
    for (int i = 0; i < 8; i++) {
      jacobian d2;
      j_double(&d2, &base);
      base = d2;
    }
  }
  return tbl;
}

inline std::string hex_of(const uint8_t *b, int n) {
  static const char *d = "0123456789abcdef";
  std::string s;
  for (int i = 0; i < n; i++) {
    s.push_back(d[b[i] >> 4]);
    s.push_back(d[b[i] & 15]);
  }
  return s;
}

inline std::string base58check(uint8_t version, const uint8_t payload[20]) {
  uint8_t body[25];
  body[0] = version;
  memcpy(body + 1, payload, 20);
  uint8_t s1[32], s2[32];
  sha256(body, 21, s1);
  sha256(s1, 32, s2);
  memcpy(body + 21, s2, 4);

  int zeros = 0;
  while (zeros < 25 && body[zeros] == 0) zeros++;
  std::vector<uint8_t> digits(body, body + 25);
  std::string out;
  static const char *ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
  size_t begin = 0;
  while (begin < digits.size()) {
    uint32_t rem = 0;
    bool nonzero = false;
    for (size_t i = begin; i < digits.size(); i++) {
      uint32_t cur = rem * 256 + digits[i];
      digits[i] = (uint8_t)(cur / 58);
      rem = cur % 58;
      if (digits[i]) nonzero = true;
    }
    out.push_back(ALPHABET[rem]);
    if (!nonzero) break;
  }
  for (int i = 0; i < zeros; i++) out.push_back('1');
  std::reverse(out.begin(), out.end());
  return out;
}

inline std::string bech32_p2wpkh(const uint8_t program[20]) {
  static const char *CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l";
  std::vector<uint8_t> data(1, 0);  // witness version 0
  uint32_t acc = 0;
  int bits = 0;
  for (int i = 0; i < 20; i++) {
    acc = (acc << 8) | program[i];
    bits += 8;
    while (bits >= 5) {
      bits -= 5;
      data.push_back((uint8_t)((acc >> bits) & 31));
    }
  }
  if (bits) data.push_back((uint8_t)((acc << (5 - bits)) & 31));

  static const uint32_t GEN[5] = {0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3};
  std::vector<uint8_t> values;
  values.push_back('b' >> 5);
  values.push_back('c' >> 5);
  values.push_back(0);
  values.push_back('b' & 31);
  values.push_back('c' & 31);
  values.insert(values.end(), data.begin(), data.end());
  for (int i = 0; i < 6; i++) values.push_back(0);
  uint32_t chk = 1;
  for (uint8_t v : values) {
    uint32_t top = chk >> 25;
    chk = ((chk & 0x1ffffff) << 5) ^ v;
    for (int i = 0; i < 5; i++)
      if ((top >> i) & 1) chk ^= GEN[i];
  }
  chk ^= 1;
  std::string out = "bc1";
  for (uint8_t v : data) out.push_back(CHARSET[v]);
  for (int i = 0; i < 6; i++) out.push_back(CHARSET[(chk >> (5 * (5 - i))) & 31]);
  return out;
}

#endif  // SECP256K1_GPU_CUH
