// SHA-512, HMAC-SHA-512, PBKDF2-HMAC-SHA-512 and BIP32 CKDpriv for the CUDA
// weak-entropy scanners. Only what BIP39 seed derivation needs.

#pragma once

#include <cstdint>
#include <cstring>

__device__ __constant__ uint64_t D_K512[80] = {
    0x428a2f98d728ae22ULL, 0x7137449123ef65cdULL, 0xb5c0fbcfec4d3b2fULL, 0xe9b5dba58189dbbcULL,
    0x3956c25bf348b538ULL, 0x59f111f1b605d019ULL, 0x923f82a4af194f9bULL, 0xab1c5ed5da6d8118ULL,
    0xd807aa98a3030242ULL, 0x12835b0145706fbeULL, 0x243185be4ee4b28cULL, 0x550c7dc3d5ffb4e2ULL,
    0x72be5d74f27b896fULL, 0x80deb1fe3b1696b1ULL, 0x9bdc06a725c71235ULL, 0xc19bf174cf692694ULL,
    0xe49b69c19ef14ad2ULL, 0xefbe4786384f25e3ULL, 0x0fc19dc68b8cd5b5ULL, 0x240ca1cc77ac9c65ULL,
    0x2de92c6f592b0275ULL, 0x4a7484aa6ea6e483ULL, 0x5cb0a9dcbd41fbd4ULL, 0x76f988da831153b5ULL,
    0x983e5152ee66dfabULL, 0xa831c66d2db43210ULL, 0xb00327c898fb213fULL, 0xbf597fc7beef0ee4ULL,
    0xc6e00bf33da88fc2ULL, 0xd5a79147930aa725ULL, 0x06ca6351e003826fULL, 0x142929670a0e6e70ULL,
    0x27b70a8546d22ffcULL, 0x2e1b21385c26c926ULL, 0x4d2c6dfc5ac42aedULL, 0x53380d139d95b3dfULL,
    0x650a73548baf63deULL, 0x766a0abb3c77b2a8ULL, 0x81c2c92e47edaee6ULL, 0x92722c851482353bULL,
    0xa2bfe8a14cf10364ULL, 0xa81a664bbc423001ULL, 0xc24b8b70d0f89791ULL, 0xc76c51a30654be30ULL,
    0xd192e819d6ef5218ULL, 0xd69906245565a910ULL, 0xf40e35855771202aULL, 0x106aa07032bbd1b8ULL,
    0x19a4c116b8d2d0c8ULL, 0x1e376c085141ab53ULL, 0x2748774cdf8eeb99ULL, 0x34b0bcb5e19b48a8ULL,
    0x391c0cb3c5c95a63ULL, 0x4ed8aa4ae3418acbULL, 0x5b9cca4f7763e373ULL, 0x682e6ff3d6b2b8a3ULL,
    0x748f82ee5defb2fcULL, 0x78a5636f43172f60ULL, 0x84c87814a1f0ab72ULL, 0x8cc702081a6439ecULL,
    0x90befffa23631e28ULL, 0xa4506cebde82bde9ULL, 0xbef9a3f7b2c67915ULL, 0xc67178f2e372532bULL,
    0xca273eceea26619cULL, 0xd186b8c721c0c207ULL, 0xeada7dd6cde0eb1eULL, 0xf57d4f7fee6ed178ULL,
    0x06f067aa72176fbaULL, 0x0a637dc5a2c898a6ULL, 0x113f9804bef90daeULL, 0x1b710b35131c471bULL,
    0x28db77f523047d84ULL, 0x32caab7b40c72493ULL, 0x3c9ebe0a15c9bebcULL, 0x431d67c49c100d4cULL,
    0x4cc5d4becb3e42b6ULL, 0x597f299cfc657e2aULL, 0x5fcb6fab3ad6faecULL, 0x6c44198c4a475817ULL};

__device__ __forceinline__ uint64_t rotr64(uint64_t x, int n) { return (x >> n) | (x << (64 - n)); }

// One SHA-512 compression of a 128-byte block into the running state.
//
// The message schedule is the textbook w[80] rather than the usual 16-word
// ring. The ring is ~1.8x faster here, but under nvcc 12.8 / -arch=sm_120 it
// miscompiles once inlined into the scanner kernel: --verify came back with the
// wrong mnemonic for seed 0 (i.e. it corrupted state computed *before* any
// SHA-512 call) while the identical code passed --selftest in a small kernel.
// Both the `w[i & 15]` form and a fully index-literal 5x16 form reproduced it.
// The scanner is correctness-critical, so this keeps the slower schedule; the
// selftest vectors below are the guard if it is ever revisited.
__device__ __forceinline__ void sha512_compress(uint64_t h[8], const uint8_t block[128]) {
  uint64_t w[80];
#pragma unroll
  for (int i = 0; i < 16; i++) {
    uint64_t v = 0;
    for (int b = 0; b < 8; b++) v = (v << 8) | block[i * 8 + b];
    w[i] = v;
  }
  for (int i = 16; i < 80; i++) {
    uint64_t s0 = rotr64(w[i - 15], 1) ^ rotr64(w[i - 15], 8) ^ (w[i - 15] >> 7);
    uint64_t s1 = rotr64(w[i - 2], 19) ^ rotr64(w[i - 2], 61) ^ (w[i - 2] >> 6);
    w[i] = w[i - 16] + s0 + w[i - 7] + s1;
  }
  uint64_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], hh = h[7];
  for (int i = 0; i < 80; i++) {
    uint64_t S1 = rotr64(e, 14) ^ rotr64(e, 18) ^ rotr64(e, 41);
    uint64_t ch = (e & f) ^ ((~e) & g);
    uint64_t t1 = hh + S1 + ch + D_K512[i] + w[i];
    uint64_t S0 = rotr64(a, 28) ^ rotr64(a, 34) ^ rotr64(a, 39);
    uint64_t maj = (a & b) ^ (a & c) ^ (b & c);
    uint64_t t2 = S0 + maj;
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

__device__ __forceinline__ void sha512_init(uint64_t h[8]) {
  h[0] = 0x6a09e667f3bcc908ULL;
  h[1] = 0xbb67ae8584caa73bULL;
  h[2] = 0x3c6ef372fe94f82bULL;
  h[3] = 0xa54ff53a5f1d36f1ULL;
  h[4] = 0x510e527fade682d1ULL;
  h[5] = 0x9b05688c2b3e6c1fULL;
  h[6] = 0x1f83d9abfb41bd6bULL;
  h[7] = 0x5be0cd19137e2179ULL;
}

__device__ __forceinline__ void sha512_state_bytes(const uint64_t h[8], uint8_t out[64]) {
#pragma unroll
  for (int i = 0; i < 8; i++)
    for (int b = 0; b < 8; b++) out[i * 8 + b] = (uint8_t)(h[i] >> (56 - 8 * b));
}

__device__ __forceinline__ void sha512(const uint8_t *msg, uint32_t len, uint8_t out[64]) {
  uint64_t h[8];
  sha512_init(h);
  uint8_t block[128];
  uint32_t off = 0;
  while (len - off >= 128) {
    sha512_compress(h, msg + off);
    off += 128;
  }
  uint32_t rem = len - off;
  for (uint32_t i = 0; i < rem; i++) block[i] = msg[off + i];
  block[rem] = 0x80;
  for (uint32_t i = rem + 1; i < 128; i++) block[i] = 0;
  if (rem >= 112) {
    sha512_compress(h, block);
    for (int i = 0; i < 128; i++) block[i] = 0;
  }
  uint64_t bits = (uint64_t)len * 8;
  for (int i = 0; i < 8; i++) block[120 + i] = (uint8_t)(bits >> (56 - 8 * i));
  sha512_compress(h, block);
  sha512_state_bytes(h, out);
}

__device__ __forceinline__ void hmac_sha512(const uint8_t *key, uint32_t keylen, const uint8_t *msg,
                                            uint32_t msglen, uint8_t out[64]) {
  // RFC 2104: keys longer than the block size are replaced by their digest.
  uint8_t keybuf[64];
  if (keylen > 128) {
    sha512(key, keylen, keybuf);
    key = keybuf;
    keylen = 64;
  }
  uint8_t pad[128];
  uint64_t inner[8], outer[8];
  for (uint32_t i = 0; i < 128; i++) pad[i] = (i < keylen ? key[i] : 0) ^ 0x36;
  sha512_init(inner);
  sha512_compress(inner, pad);
  for (uint32_t i = 0; i < 128; i++) pad[i] ^= 0x36 ^ 0x5c;
  sha512_init(outer);
  sha512_compress(outer, pad);

  // Inner hash over the message, continuing from the ipad block.
  uint64_t h[8];
  for (int i = 0; i < 8; i++) h[i] = inner[i];
  uint32_t off = 0;
  while (msglen - off >= 128) {
    sha512_compress(h, msg + off);
    off += 128;
  }
  uint8_t block[128];
  uint32_t rem = msglen - off;
  for (uint32_t i = 0; i < rem; i++) block[i] = msg[off + i];
  block[rem] = 0x80;
  for (uint32_t i = rem + 1; i < 128; i++) block[i] = 0;
  if (rem >= 112) {
    sha512_compress(h, block);
    for (int i = 0; i < 128; i++) block[i] = 0;
  }
  uint64_t bits = (uint64_t)(128 + msglen) * 8;
  for (int i = 0; i < 8; i++) block[120 + i] = (uint8_t)(bits >> (56 - 8 * i));
  sha512_compress(h, block);
  uint8_t ihash[64];
  sha512_state_bytes(h, ihash);

  for (int i = 0; i < 8; i++) h[i] = outer[i];
  for (int i = 0; i < 64; i++) block[i] = ihash[i];
  block[64] = 0x80;
  for (int i = 65; i < 128; i++) block[i] = 0;
  bits = (uint64_t)(128 + 64) * 8;
  for (int i = 0; i < 8; i++) block[120 + i] = (uint8_t)(bits >> (56 - 8 * i));
  sha512_compress(h, block);
  sha512_state_bytes(h, out);
}

// PBKDF2-HMAC-SHA-512 with dkLen == 64, i.e. exactly one output block.
// The ipad/opad states depend only on the password, so they are hoisted out of
// the iteration loop; that is what makes 2048 rounds two compressions each.
__device__ __forceinline__ void pbkdf2_hmac_sha512_64(const uint8_t *pw, uint32_t pwlen, const uint8_t *salt,
                                                      uint32_t saltlen, uint32_t rounds, uint8_t out[64]) {
  // A 24-word BIP39 mnemonic exceeds the 128-byte HMAC block, so RFC 2104's
  // long-key rule applies before the ipad/opad states are built.
  uint8_t pwbuf[64];
  if (pwlen > 128) {
    sha512(pw, pwlen, pwbuf);
    pw = pwbuf;
    pwlen = 64;
  }
  uint8_t pad[128];
  uint64_t ipad_state[8], opad_state[8];
  for (uint32_t i = 0; i < 128; i++) pad[i] = (i < pwlen ? pw[i] : 0) ^ 0x36;
  sha512_init(ipad_state);
  sha512_compress(ipad_state, pad);
  for (uint32_t i = 0; i < 128; i++) pad[i] ^= 0x36 ^ 0x5c;
  sha512_init(opad_state);
  sha512_compress(opad_state, pad);

  // U1 = HMAC(pw, salt || 0x00000001)
  uint8_t block[128];
  uint64_t h[8];
  for (int i = 0; i < 8; i++) h[i] = ipad_state[i];
  uint32_t total = saltlen + 4;
  uint32_t off = 0;
  while (total - off >= 128) {
    for (int i = 0; i < 128; i++) {
      uint32_t p = off + i;
      block[i] = p < saltlen ? salt[p] : (p == saltlen + 3 ? 1 : 0);
    }
    sha512_compress(h, block);
    off += 128;
  }
  uint32_t rem = total - off;
  for (uint32_t i = 0; i < rem; i++) {
    uint32_t p = off + i;
    block[i] = p < saltlen ? salt[p] : (p == saltlen + 3 ? 1 : 0);
  }
  block[rem] = 0x80;
  for (uint32_t i = rem + 1; i < 128; i++) block[i] = 0;
  if (rem >= 112) {
    sha512_compress(h, block);
    for (int i = 0; i < 128; i++) block[i] = 0;
  }
  uint64_t bits = (uint64_t)(128 + total) * 8;
  for (int i = 0; i < 8; i++) block[120 + i] = (uint8_t)(bits >> (56 - 8 * i));
  sha512_compress(h, block);
  uint8_t u[64];
  sha512_state_bytes(h, u);

  for (int i = 0; i < 8; i++) h[i] = opad_state[i];
  for (int i = 0; i < 64; i++) block[i] = u[i];
  block[64] = 0x80;
  for (int i = 65; i < 128; i++) block[i] = 0;
  bits = (uint64_t)(128 + 64) * 8;
  for (int i = 0; i < 8; i++) block[120 + i] = (uint8_t)(bits >> (56 - 8 * i));
  sha512_compress(h, block);
  sha512_state_bytes(h, u);

  for (int i = 0; i < 64; i++) out[i] = u[i];

  // U2..Uc, each a fixed 64-byte message so both blocks are precomputed states.
  for (uint32_t r = 1; r < rounds; r++) {
    for (int i = 0; i < 8; i++) h[i] = ipad_state[i];
    for (int i = 0; i < 64; i++) block[i] = u[i];
    block[64] = 0x80;
    for (int i = 65; i < 128; i++) block[i] = 0;
    bits = (uint64_t)(128 + 64) * 8;
    for (int i = 0; i < 8; i++) block[120 + i] = (uint8_t)(bits >> (56 - 8 * i));
    sha512_compress(h, block);
    sha512_state_bytes(h, u);

    for (int i = 0; i < 8; i++) h[i] = opad_state[i];
    for (int i = 0; i < 64; i++) block[i] = u[i];
    block[64] = 0x80;
    for (int i = 65; i < 128; i++) block[i] = 0;
    for (int i = 0; i < 8; i++) block[120 + i] = (uint8_t)(bits >> (56 - 8 * i));
    sha512_compress(h, block);
    sha512_state_bytes(h, u);

    for (int i = 0; i < 64; i++) out[i] ^= u[i];
  }
}
