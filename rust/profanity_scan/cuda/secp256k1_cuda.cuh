// Shared secp256k1 / hashing / index-lookup core for the CUDA weak-entropy
// scanners in this directory.
//
// Everything here is agnostic to how a private key was produced; each scanner
// supplies its own key source and kernel.

#pragma once

#include <cuda_runtime.h>

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#ifndef HD
#define HD __host__ __device__ __forceinline__
#endif

static void cuda_check(cudaError_t err, const char *what) {
  if (err != cudaSuccess) {
    fprintf(stderr, "cuda error: %s: %s\n", what, cudaGetErrorString(err));
    exit(1);
  }
}

// ---------------------------------------------------------------- field ----
// p = 2^256 - 0x1000003d1

struct fe {
  uint64_t v[4];
};

__device__ __constant__ uint64_t D_P[4] = {0xfffffffefffffc2fULL, 0xffffffffffffffffULL,
                                           0xffffffffffffffffULL, 0xffffffffffffffffULL};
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

__device__ __constant__ uint32_t D_K256[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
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

// ------------------------------------------------------------------ index ----

__device__ __constant__ uint8_t D_N[32] = {0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
                                           0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xfe,
                                           0xba, 0xae, 0xdc, 0xe6, 0xaf, 0x48, 0xa0, 0x3b,
                                           0xbf, 0xd2, 0x5e, 0x8c, 0xd0, 0x36, 0x41, 0x41};
static const uint8_t H_N[32] = {0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
                                0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xfe,
                                0xba, 0xae, 0xdc, 0xe6, 0xaf, 0x48, 0xa0, 0x3b,
                                0xbf, 0xd2, 0x5e, 0x8c, 0xd0, 0x36, 0x41, 0x41};

// True when 0 < key < n, i.e. the bytes are a usable secp256k1 scalar.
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

// key = value mod n, for sources that feed raw entropy straight in as a scalar.
HD void reduce_mod_n(uint8_t key[32]) {
  const uint8_t *n =
#ifdef __CUDA_ARCH__
      D_N;
#else
      H_N;
#endif
  // A 256-bit value is < 2n, so at most one conditional subtraction is needed.
  bool ge = true;
  for (int i = 0; i < 32; i++) {
    if (key[i] > n[i]) break;
    if (key[i] < n[i]) {
      ge = false;
      break;
    }
  }
  if (ge) {
    int borrow = 0;
    for (int i = 31; i >= 0; i--) {
      int cur = (int)key[i] - (int)n[i] - borrow;
      borrow = cur < 0;
      key[i] = (uint8_t)(cur & 0xff);
    }
  }
}

// a = (a + b) mod n, for BIP32 CKDpriv.
HD void add_mod_n(uint8_t a[32], const uint8_t b[32]) {
  uint32_t carry = 0;
  for (int i = 31; i >= 0; i--) {
    uint32_t s = (uint32_t)a[i] + (uint32_t)b[i] + carry;
    a[i] = (uint8_t)(s & 0xff);
    carry = s >> 8;
  }
  // The sum is < 2n even with the carry out, so one conditional subtraction suffices.
  const uint8_t *n =
#ifdef __CUDA_ARCH__
      D_N;
#else
      H_N;
#endif
  bool ge = carry != 0;
  if (!ge) {
    ge = true;
    for (int i = 0; i < 32; i++) {
      if (a[i] > n[i]) break;
      if (a[i] < n[i]) {
        ge = false;
        break;
      }
    }
  }
  if (ge) {
    int borrow = 0;
    for (int i = 31; i >= 0; i--) {
      int cur = (int)a[i] - (int)n[i] - borrow;
      borrow = cur < 0;
      a[i] = (uint8_t)(cur & 0xff);
    }
  }
}

struct Hit {
  uint64_t seed;  // scanner-defined tag: MT seed, scalar, wordlist offset
  uint8_t variant;  // 0 comp, 1 uncomp, 2 p2sh
  uint8_t key[32];
  uint8_t h160[20];
};

struct ClosestMatch {
  uint32_t h160_prefix;
  uint64_t tag;
  uint8_t h160[20];
  uint8_t key[32];
};

__device__ __forceinline__ void maybe_update_closest(const uint8_t key[32], uint64_t tag, const uint8_t h[20],
                                                     const uint8_t *target_h160, ClosestMatch *closest) {
  if (!target_h160 || !closest) return;
  uint32_t prefix = 0;
  while (prefix < 20 && h[prefix] == target_h160[prefix]) prefix++;
  if (prefix == 0) return;
  for (;;) {
    uint32_t cur = closest->h160_prefix;
    if (prefix <= cur) return;
    if (atomicCAS(&closest->h160_prefix, cur, prefix) == cur) {
      closest->tag = tag;
      for (int i = 0; i < 20; i++) closest->h160[i] = h[i];
      for (int i = 0; i < 32; i++) closest->key[i] = key[i];
      return;
    }
  }
}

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

static std::vector<affine> build_table() {
  // G in affine coordinates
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
    // base *= 256
    for (int i = 0; i < 8; i++) {
      jacobian d2;
      j_double(&d2, &base);
      base = d2;
    }
  }
  return tbl;
}

static const char *arg_value(int argc, char **argv, const char *name) {
  for (int i = 1; i + 1 < argc; i++)
    if (strcmp(argv[i], name) == 0) return argv[i + 1];
  return nullptr;
}

static bool arg_flag(int argc, char **argv, const char *name) {
  for (int i = 1; i < argc; i++)
    if (strcmp(argv[i], name) == 0) return true;
  return false;
}

static std::string hex_of(const uint8_t *b, int n) {
  static const char *d = "0123456789abcdef";
  std::string s;
  for (int i = 0; i < n; i++) {
    s.push_back(d[b[i] >> 4]);
    s.push_back(d[b[i] & 15]);
  }
  return s;
}

static std::string base58check(uint8_t version, const uint8_t payload[20]) {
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

// Serialises the compressed public key for a scalar. Returns false at infinity.
HD bool pubkey_compressed(const uint8_t key[32], const affine *tbl, uint8_t out[33]) {
  jacobian j;
  scalar_mul_g(&j, key, tbl);
  affine p;
  j_to_affine(&p, &j);
  if (fe_is_zero(&p.x) && fe_is_zero(&p.y)) return false;
  out[0] = (p.y.v[0] & 1) ? 0x03 : 0x02;
  for (int i = 0; i < 4; i++)
    for (int b = 0; b < 8; b++) out[1 + i * 8 + b] = (uint8_t)(p.x.v[3 - i] >> (56 - 8 * b));
  return true;
}

// ------------------------------------------------------- key -> hash160s ----

// Derives the three hash160s a secp256k1 key can be funded under and reports
// any that are present in the index. Shared by every scanner in this directory.
__device__ __forceinline__ void check_pubkey(const uint8_t key[32], uint64_t tag, uint32_t variant_mask,
                                             const affine *p, const uint32_t *__restrict__ bloom,
                                             uint64_t bloom_mask, const uint8_t *__restrict__ records,
                                             uint64_t record_count, Hit *hits, uint32_t *hit_count,
                                             uint32_t hit_capacity, const uint8_t *target_h160 = nullptr,
                                             ClosestMatch *closest = nullptr) {
  if (fe_is_zero(&p->x) && fe_is_zero(&p->y)) return;

  uint8_t xb[32], yb[32];
  for (int i = 0; i < 4; i++) {
    for (int b = 0; b < 8; b++) {
      xb[i * 8 + b] = (uint8_t)(p->x.v[3 - i] >> (56 - 8 * b));
      yb[i * 8 + b] = (uint8_t)(p->y.v[3 - i] >> (56 - 8 * b));
    }
  }

  uint8_t comp[33];
  comp[0] = (p->y.v[0] & 1) ? 0x03 : 0x02;
  for (int i = 0; i < 32; i++) comp[1 + i] = xb[i];

  uint8_t h[20];
  for (int variant = 0; variant < 3; variant++) {
    if (!(variant_mask & (1u << variant))) continue;
    if (variant == 0) {
      hash160(comp, 33, h);
    } else if (variant == 1) {
      uint8_t uncomp[65];
      uncomp[0] = 0x04;
      for (int i = 0; i < 32; i++) uncomp[1 + i] = xb[i];
      for (int i = 0; i < 32; i++) uncomp[33 + i] = yb[i];
      hash160(uncomp, 65, h);
    } else {
      uint8_t ch[20];
      hash160(comp, 33, ch);
      uint8_t redeem[22];
      redeem[0] = 0x00;
      redeem[1] = 0x14;
      for (int i = 0; i < 20; i++) redeem[2 + i] = ch[i];
      hash160(redeem, 22, h);
    }
    if (variant == 0) maybe_update_closest(key, tag, h, target_h160, closest);
    if (!bloom_probe(bloom, bloom_mask, h)) continue;
    if (!index_contains(records, record_count, h)) continue;
    uint32_t slot = atomicAdd(hit_count, 1u);
    if (slot < hit_capacity) {
      hits[slot].seed = tag;
      hits[slot].variant = (uint8_t)variant;
      for (int i = 0; i < 32; i++) hits[slot].key[i] = key[i];
      for (int i = 0; i < 20; i++) hits[slot].h160[i] = h[i];
    }
  }
}

__device__ __forceinline__ void check_key(const uint8_t key[32], uint64_t tag, uint32_t variant_mask,
                                          const affine *__restrict__ tbl, const uint32_t *__restrict__ bloom,
                                          uint64_t bloom_mask, const uint8_t *__restrict__ records,
                                          uint64_t record_count, Hit *hits, uint32_t *hit_count,
                                          uint32_t hit_capacity, const uint8_t *target_h160 = nullptr,
                                          ClosestMatch *closest = nullptr) {
  jacobian j;
  scalar_mul_g(&j, key, tbl);
  affine p;
  j_to_affine(&p, &j);
  check_pubkey(key, tag, variant_mask, &p, bloom, bloom_mask, records, record_count, hits, hit_count,
               hit_capacity, target_h160, closest);
}

// -------------------------------------------------------------- scan host ----

// Loads a packed hash160 index, sizes and fills a Bloom filter, and holds the
// device-side buffers a scan kernel needs.
struct ScanIndex {
  std::vector<uint8_t> records;
  uint64_t record_count = 0;
  uint64_t bloom_mask = 0;

  affine *d_tbl = nullptr;
  uint32_t *d_bloom = nullptr;
  uint8_t *d_records = nullptr;
  Hit *d_hits = nullptr;
  uint32_t *d_hit_count = nullptr;
  static const uint32_t hit_capacity = 4096;

  bool load(const char *path, const std::vector<affine> &tbl) {
    FILE *f = fopen(path, "rb");
    if (!f) {
      fprintf(stderr, "cannot open %s\n", path);
      return false;
    }
    fseeko(f, 0, SEEK_END);
    off_t bytes = ftello(f);
    fseeko(f, 0, SEEK_SET);
    if (bytes <= 0 || bytes % 20 != 0) {
      fprintf(stderr, "index size not a multiple of 20\n");
      fclose(f);
      return false;
    }
    record_count = (uint64_t)bytes / 20;
    records.resize((size_t)bytes);
    if (fread(records.data(), 1, (size_t)bytes, f) != (size_t)bytes) {
      fprintf(stderr, "short read on index\n");
      fclose(f);
      return false;
    }
    fclose(f);
    fprintf(stderr, "index: %llu hash160 records\n", (unsigned long long)record_count);

    uint64_t bloom_bits = 1;
    while (bloom_bits < record_count * 32) bloom_bits <<= 1;
    bloom_mask = bloom_bits - 1;
    std::vector<uint32_t> bloom((size_t)(bloom_bits / 32), 0u);
    for (uint64_t i = 0; i < record_count; i++) {
      const uint8_t *h = records.data() + i * 20;
      uint64_t a = 0, b = 0;
      for (int k = 0; k < 8; k++) a |= (uint64_t)h[k] << (8 * k);
      for (int k = 0; k < 8; k++) b |= (uint64_t)h[k + 8] << (8 * k);
      b |= 1;
      for (int k = 0; k < 4; k++) {
        uint64_t bit = (a + b * (uint64_t)k) & bloom_mask;
        bloom[bit >> 5] |= 1u << (bit & 31);
      }
    }
    fprintf(stderr, "bloom: %llu bits (%llu MiB)\n", (unsigned long long)bloom_bits,
            (unsigned long long)(bloom_bits / 8 / 1024 / 1024));

    cuda_check(cudaMalloc(&d_tbl, tbl.size() * sizeof(affine)), "malloc tbl");
    cuda_check(cudaMemcpy(d_tbl, tbl.data(), tbl.size() * sizeof(affine), cudaMemcpyHostToDevice), "copy tbl");
    cuda_check(cudaMalloc(&d_bloom, bloom.size() * sizeof(uint32_t)), "malloc bloom");
    cuda_check(cudaMemcpy(d_bloom, bloom.data(), bloom.size() * sizeof(uint32_t), cudaMemcpyHostToDevice),
               "copy bloom");
    cuda_check(cudaMalloc(&d_records, records.size()), "malloc records");
    cuda_check(cudaMemcpy(d_records, records.data(), records.size(), cudaMemcpyHostToDevice), "copy records");
    cuda_check(cudaMalloc(&d_hits, hit_capacity * sizeof(Hit)), "malloc hits");
    cuda_check(cudaMalloc(&d_hit_count, sizeof(uint32_t)), "malloc hit count");
    cuda_check(cudaMemset(d_hit_count, 0, sizeof(uint32_t)), "memset hit count");
    return true;
  }

  // Copies back any hits found since the last call and writes them as JSONL.
  uint32_t drain(uint32_t already_reported, FILE *out, const char *tag_name, bool packed_seed_offset) {
    uint32_t total = 0;
    cuda_check(cudaMemcpy(&total, d_hit_count, sizeof(uint32_t), cudaMemcpyDeviceToHost), "copy hit count");
    if (total <= already_reported) return already_reported;
    uint32_t have = std::min(total, hit_capacity);
    std::vector<Hit> hits(have);
    cuda_check(cudaMemcpy(hits.data(), d_hits, have * sizeof(Hit), cudaMemcpyDeviceToHost), "copy hits");
    for (uint32_t i = already_reported; i < have; i++) {
      const Hit &h = hits[i];
      const char *label = h.variant == 0 ? "comp" : (h.variant == 1 ? "uncomp" : "p2sh");
      uint8_t version = h.variant == 2 ? 5 : 0;
      uint32_t seed = packed_seed_offset ? (uint32_t)(h.seed >> 32) : (uint32_t)h.seed;
      uint32_t offset = packed_seed_offset ? (uint32_t)(h.seed & 0xffffffffu) : 0u;
      std::string line = std::string("{\"") + tag_name + "\":" + std::to_string(seed) + ",\"offset\":" +
                         std::to_string(offset) + ",\"privkey_hex\":\"" + hex_of(h.key, 32) +
                         "\",\"variant\":\"" + label + "\",\"hash160_hex\":\"" + hex_of(h.h160, 20) +
                         "\",\"address\":\"" + base58check(version, h.h160) + "\"}\n";
      fputs(line.c_str(), out ? out : stdout);
    }
    if (out) fflush(out);
    return have;
  }

  void free_device() {
    cudaFree(d_tbl);
    cudaFree(d_bloom);
    cudaFree(d_records);
    cudaFree(d_hits);
    cudaFree(d_hit_count);
  }
};

// Parses a comma-separated --variants spec into a bitmask (comp|uncomp|p2sh).
static bool parse_variants(const char *spec, uint32_t *mask) {
  *mask = 0;
  std::string s(spec);
  size_t pos = 0;
  while (pos <= s.size()) {
    size_t comma = s.find(',', pos);
    std::string token = s.substr(pos, comma == std::string::npos ? std::string::npos : comma - pos);
    if (token == "comp") *mask |= 1;
    else if (token == "uncomp") *mask |= 2;
    else if (token == "p2sh") *mask |= 4;
    else if (!token.empty()) {
      fprintf(stderr, "unknown variant '%s'\n", token.c_str());
      return false;
    }
    if (comma == std::string::npos) break;
    pos = comma + 1;
  }
  if (!*mask) {
    fprintf(stderr, "--variants selected nothing\n");
    return false;
  }
  return true;
}
