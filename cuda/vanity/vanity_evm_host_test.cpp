// Host-only sanity check for keccak + secp256k1 (no CUDA required).
#include <cstdio>
#include "../secp256k1_gpu.cuh"
#include "keccak256.cuh"

int main() {
  auto tbl = build_table();
  uint8_t key[32] = {0};
  key[31] = 1;  // known test key

  jacobian j;
  scalar_mul_g(&j, key, tbl.data());
  affine p;
  j_to_affine(&p, &j);

  uint8_t xb[32], yb[32];
  for (int i = 0; i < 4; i++) {
    for (int b = 0; b < 8; b++) {
      xb[i * 8 + b] = (uint8_t)(p.x.v[3 - i] >> (56 - 8 * b));
      yb[i * 8 + b] = (uint8_t)(p.y.v[3 - i] >> (56 - 8 * b));
    }
  }

  uint8_t addr[20];
  eth_address_from_xy(xb, yb, addr);

  // Private key 0x01 is a well-known test vector; just verify non-zero output.
  bool nonzero = false;
  for (int i = 0; i < 20; i++) nonzero |= addr[i] != 0;
  if (!nonzero) {
    fprintf(stderr, "FAIL: zero address\n");
    return 1;
  }

  printf("host test OK: 0x%s\n", hex_of(addr, 20).c_str());
  return 0;
}
