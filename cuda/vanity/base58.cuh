// Base58Check encoding for CUDA device and host (Bitcoin P2PKH / WIF).

#ifndef BASE58_CUH
#define BASE58_CUH

#include <cstdint>
#include <cstring>

#ifndef HD
#ifdef __CUDACC__
#define HD __host__ __device__ __forceinline__
#else
#define HD inline
#endif
#endif

HD char base58_lookup(int rem) {
  // String literal is usable from both host and device.
  return "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"[rem];
}

// Encode exactly 25 bytes (version + 20-byte payload + 4-byte checksum) to base58.
// out must hold at least 35 chars (+ NUL). Returns encoded length.
HD int base58_encode_25(const uint8_t in[25], char *out, int outcap) {
  uint8_t digits[25];
  for (int i = 0; i < 25; i++) digits[i] = in[i];

  int zeros = 0;
  while (zeros < 25 && in[zeros] == 0) zeros++;

  char tmp[40];
  int tmplen = 0;
  int begin = 0;
  int len = 25;

  while (begin < len) {
    uint32_t rem = 0;
    bool nonzero = false;
    for (int i = begin; i < len; i++) {
      uint32_t cur = rem * 256u + digits[i];
      digits[i] = (uint8_t)(cur / 58u);
      rem = cur % 58u;
      if (digits[i]) nonzero = true;
    }
    if (tmplen < (int)sizeof(tmp)) tmp[tmplen++] = base58_lookup(rem);
    if (!nonzero) break;
  }

  int outlen = 0;
  for (int i = 0; i < zeros && outlen < outcap - 1; i++) out[outlen++] = '1';
  for (int i = tmplen - 1; i >= 0 && outlen < outcap - 1; i--) out[outlen++] = tmp[i];
  out[outlen] = '\0';
  return outlen;
}

// Variable-length base58 (for WIF on host).
HD int base58_encode(const uint8_t *in, int inlen, char *out, int outcap) {
  uint8_t digits[40];
  if (inlen > 40) return 0;
  for (int i = 0; i < inlen; i++) digits[i] = in[i];

  int zeros = 0;
  while (zeros < inlen && in[zeros] == 0) zeros++;

  char tmp[56];
  int tmplen = 0;
  int begin = 0;
  int len = inlen;

  while (begin < len) {
    uint32_t rem = 0;
    bool nonzero = false;
    for (int i = begin; i < len; i++) {
      uint32_t cur = rem * 256u + digits[i];
      digits[i] = (uint8_t)(cur / 58u);
      rem = cur % 58u;
      if (digits[i]) nonzero = true;
    }
    if (tmplen < (int)sizeof(tmp)) tmp[tmplen++] = base58_lookup(rem);
    if (!nonzero) break;
  }

  int outlen = 0;
  for (int i = 0; i < zeros && outlen < outcap - 1; i++) out[outlen++] = '1';
  for (int i = tmplen - 1; i >= 0 && outlen < outcap - 1; i--) out[outlen++] = tmp[i];
  out[outlen] = '\0';
  return outlen;
}

#endif  // BASE58_CUH
