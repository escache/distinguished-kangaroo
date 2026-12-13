// Keccak-256 (Ethereum variant) for CUDA device and host.
// Not SHA3-256 — Ethereum uses the original Keccak padding.

#ifndef KECCAK256_CUH
#define KECCAK256_CUH

#include <cstdint>

#ifndef HD
#ifdef __CUDACC__
#define HD __host__ __device__ __forceinline__
#else
#define HD inline
#endif
#endif

HD uint64_t keccak_rotl64(uint64_t x, int n) { return (x << n) | (x >> (64 - n)); }

HD void keccak_f1600(uint64_t st[25]) {
  static const uint64_t RC[24] = {
      0x0000000000000001ULL, 0x0000000000008082ULL, 0x800000000000808aULL, 0x8000000080008000ULL,
      0x000000000000808bULL, 0x0000000080000001ULL, 0x8000000080008081ULL, 0x8000000000008009ULL,
      0x000000000000008aULL, 0x0000000000000088ULL, 0x0000000080008009ULL, 0x000000008000000aULL,
      0x000000008000808bULL, 0x800000000000008bULL, 0x8000000000008089ULL, 0x8000000000008003ULL,
      0x8000000000008002ULL, 0x8000000000000080ULL, 0x000000000000800aULL, 0x800000008000000aULL,
      0x8000000080008081ULL, 0x8000000000008080ULL, 0x0000000080000001ULL, 0x8000000080008008ULL};
  static const int R[25] = {0,  1,  62, 28, 27, 36, 44, 6,  55, 20, 3,  10, 43, 25, 39, 41, 45,
                            15, 21, 8,  18, 2,  61, 56, 14};

  for (int round = 0; round < 24; round++) {
    uint64_t C[5], D[5];
    for (int x = 0; x < 5; x++) C[x] = st[x] ^ st[x + 5] ^ st[x + 10] ^ st[x + 15] ^ st[x + 20];
    for (int x = 0; x < 5; x++) {
      D[x] = C[(x + 4) % 5] ^ keccak_rotl64(C[(x + 1) % 5], 1);
      for (int y = 0; y < 5; y++) st[x + 5 * y] ^= D[x];
    }
    uint64_t B[25];
    for (int x = 0; x < 5; x++) {
      for (int y = 0; y < 5; y++) {
        B[y + 5 * ((2 * x + 3 * y) % 5)] = keccak_rotl64(st[x + 5 * y], R[x + 5 * y]);
      }
    }
    for (int x = 0; x < 5; x++) {
      for (int y = 0; y < 5; y++) st[x + 5 * y] = B[x + 5 * y] ^ ((~B[((x + 1) % 5) + 5 * y]) & B[((x + 2) % 5) + 5 * y]);
    }
    st[0] ^= RC[round];
  }
}

// Keccak-256 of an arbitrary message (rate = 136 bytes).
HD void keccak256(const uint8_t *msg, uint32_t len, uint8_t out[32]) {
  uint64_t st[25];
  for (int i = 0; i < 25; i++) st[i] = 0;

  uint8_t block[136];
  uint32_t rate = 136;
  uint32_t offset = 0;
  while (len >= rate) {
    for (uint32_t i = 0; i < rate; i++) {
      int lane = i >> 3;
      int shift = (i & 7) * 8;
      st[lane] ^= (uint64_t)msg[offset + i] << shift;
    }
    keccak_f1600(st);
    offset += rate;
    len -= rate;
  }

  for (uint32_t i = 0; i < rate; i++) block[i] = 0;
  for (uint32_t i = 0; i < len; i++) block[i] = msg[offset + i];
  block[len] ^= 0x01;
  block[rate - 1] ^= 0x80;

  for (uint32_t i = 0; i < rate; i++) {
    int lane = i >> 3;
    int shift = (i & 7) * 8;
    st[lane] ^= (uint64_t)block[i] << shift;
  }
  keccak_f1600(st);

  for (int i = 0; i < 4; i++) {
    uint64_t v = st[i];
    for (int b = 0; b < 8; b++) out[i * 8 + b] = (uint8_t)(v >> (8 * b));
  }
}

// Ethereum address: keccak256(uncompressed_pubkey[1:65]) last 20 bytes.
HD void eth_address_from_xy(const uint8_t x[32], const uint8_t y[32], uint8_t out[20]) {
  uint8_t msg[64];
  for (int i = 0; i < 32; i++) {
    msg[i] = x[i];
    msg[32 + i] = y[i];
  }
  uint8_t hash[32];
  keccak256(msg, 64, hash);
  for (int i = 0; i < 20; i++) out[i] = hash[12 + i];
}

#endif  // KECCAK256_CUH
