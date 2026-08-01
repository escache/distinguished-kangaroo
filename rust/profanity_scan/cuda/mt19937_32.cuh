// libbitcoin-explorer 3.x entropy source (CVE-2023-39910): std::mt19937 seeded
// with a truncated 32-bit clock value, drawn through
// uniform_int_distribution<uint16_t>(0, 255).
//
// Matches weak_entropy_prng.libbitcoin_v36_entropy.

#pragma once

#include <cstdint>

#ifndef HD
#define HD __host__ __device__ __forceinline__
#endif

#define MT_DRAW_BUDGET 64

// Rejection makes a draw consume more than one output with probability 2^-24,
// so 64 outputs cover 32 bytes unless ~32 rejections land on one seed.
struct Mt32 {
  uint32_t low[MT_DRAW_BUDGET + 1];   // mt[0 .. 64]
  uint32_t high[MT_DRAW_BUDGET + 1];  // mt[397 .. 461]
  int index;

  HD void seed(uint32_t s) {
    uint32_t prev = s;
    low[0] = prev;
    for (int i = 1; i <= 397 + MT_DRAW_BUDGET; i++) {
      prev = 1812433253u * (prev ^ (prev >> 30)) + (uint32_t)i;
      if (i <= MT_DRAW_BUDGET) low[i] = prev;
      if (i >= 397) high[i - 397] = prev;
    }
    index = 0;
  }

  // Twisted, tempered output i. Valid for i < MT_DRAW_BUDGET.
  HD uint32_t next() {
    int i = index++;
    uint32_t y = (low[i] & 0x80000000u) | (low[i + 1] & 0x7fffffffu);
    y = high[i] ^ (y >> 1) ^ ((y & 1) ? 0x9908b0dfu : 0u);
    y ^= y >> 11;
    y ^= (y << 7) & 0x9d2c5680u;
    y ^= (y << 15) & 0xefc60000u;
    y ^= y >> 18;
    return y;
  }

  // libstdc++ uniform_int_distribution<uint16_t>(0, 255), Lemire form.
  HD uint32_t uniform_byte(bool *overflow) {
    const uint64_t span = 256;
    while (index < MT_DRAW_BUDGET) {
      uint64_t m = (uint64_t)next() * span;
      uint32_t l = (uint32_t)m;
      if (l < span) {
        uint32_t t = (uint32_t)(-(int64_t)span);
        if (l < t) continue;
      }
      return (uint32_t)(m >> 32);
    }
    *overflow = true;
    return 0;
  }
};

HD bool milksad_entropy(uint32_t seed, uint8_t out[32]) {
  Mt32 mt;
  mt.seed(seed);
  bool overflow = false;
  for (int i = 0; i < 32; i++) {
    out[i] = (uint8_t)mt.uniform_byte(&overflow);
    if (overflow) return false;
  }
  return true;
}

