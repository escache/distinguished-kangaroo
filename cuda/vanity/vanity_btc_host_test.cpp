// Host-only test: compressed pubkey -> hash160 -> P2PKH base58 (no CUDA).
#include <cstdio>
#include <cstring>
#include "../secp256k1_gpu.cuh"
#include "base58.cuh"

static void jacobian_to_compressed_hash160(const jacobian *j, uint8_t h160[20]) {
  affine p;
  j_to_affine(&p, j);
  uint8_t buf[33];
  buf[0] = (p.y.v[0] & 1) ? 0x03 : 0x02;
  for (int i = 0; i < 4; i++) {
    for (int b = 0; b < 8; b++) buf[1 + i * 8 + b] = (uint8_t)(p.x.v[3 - i] >> (56 - 8 * b));
  }
  hash160(buf, 33, h160);
}

static void hash160_to_p2pkh_address(const uint8_t h160[20], char addr[36]) {
  uint8_t body[25];
  body[0] = 0x00;
  memcpy(body + 1, h160, 20);
  uint8_t s1[32], s2[32];
  sha256(body, 21, s1);
  sha256(s1, 32, s2);
  memcpy(body + 21, s2, 4);
  base58_encode_25(body, addr, 36);
}

int main() {
  auto tbl = build_table();
  uint8_t key[32] = {0};
  key[31] = 1;

  jacobian j;
  scalar_mul_g(&j, key, tbl.data());
  uint8_t h160[20];
  jacobian_to_compressed_hash160(&j, h160);

  char addr[36];
  hash160_to_p2pkh_address(h160, addr);
  std::string expect = base58check(0, h160);

  if (expect != addr) {
    fprintf(stderr, "FAIL\n  got %s\n  exp %s\n", addr, expect.c_str());
    return 1;
  }
  printf("host test OK: %s\n", addr);
  return 0;
}
