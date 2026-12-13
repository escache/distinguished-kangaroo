"""Reproduce half-generator coordinates and test their puzzle relevance.

Run: python3 -m research.analysis.half_generator_cross_curve_20261020
"""

import json
import re
import subprocess
from pathlib import Path

from kangaroo_solver.ctheory import decompose_full


ROOT = Path(__file__).resolve().parents[2]
CURVES = ("secp160k1", "secp192k1", "secp224k1", "secp256k1")


def parameters(name):
    raw = subprocess.check_output(
        ["openssl", "ecparam", "-name", name, "-param_enc", "explicit", "-text", "-noout"],
        text=True,
    )

    def field(label, next_label):
        match = re.search(rf"{label}:\s*\n(.*?)(?=^{next_label}:)", raw, re.M | re.S)
        if not match:
            raise ValueError(f"missing {label} for {name}")
        return int(re.sub(r"[^0-9a-fA-F]", "", match.group(1)), 16)

    p = field("Prime", "A")
    n = field("Order", "Cofactor")
    g_raw = re.search(r"Generator \(uncompressed\):\s*\n(.*?)(?=^Order:)", raw, re.M | re.S)
    if not g_raw:
        raise ValueError(f"missing generator for {name}")
    encoded = bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "", g_raw.group(1)))
    width = (p.bit_length() + 7) // 8
    assert encoded[0] == 4 and len(encoded) == 1 + 2 * width
    gx = int.from_bytes(encoded[1:1 + width], "big")
    gy = int.from_bytes(encoded[1 + width:], "big")
    a = 0
    b = {"secp160k1": 7, "secp192k1": 3, "secp224k1": 5, "secp256k1": 7}[name]
    assert (gy * gy - gx**3 - a * gx - b) % p == 0
    return p, a, b, (gx, gy), n


def add(P, Q, p, a):
    if P is None:
        return Q
    if Q is None:
        return P
    x1, y1 = P
    x2, y2 = Q
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    slope = ((3 * x1 * x1 + a) * pow(2 * y1, -1, p) if P == Q
             else (y2 - y1) * pow(x2 - x1, -1, p)) % p
    x3 = (slope * slope - x1 - x2) % p
    return x3, (slope * (x1 - x3) - y1) % p


def multiply(k, P, p, a):
    result = None
    while k:
        if k & 1:
            result = add(result, P, p, a)
        P = add(P, P, p, a)
        k >>= 1
    return result


def main():
    rows = []
    for name in CURVES:
        p, a, b, G, n = parameters(name)
        H = multiply((n + 1) // 2, G, p, a)
        assert H is not None and add(H, H, p, a) == G
        assert multiply(n, G, p, a) is None
        assert (H[1] * H[1] - H[0]**3 - a * H[0] - b) % p == 0
        rows.append({"curve": name, "field_bits": p.bit_length(), "order_bits": n.bit_length(),
                     "half_generator_x": f"{H[0]:x}", "half_generator_y": f"{H[1]:x}",
                     "x_bits": H[0].bit_length(), "half_scalar": f"{(n+1)//2:x}",
                     "x_cubic": {key: value for key, value in decompose_full(H[0]).as_dict().items()
                                 if key in ("r1", "c1", "r2", "c2", "s3", "g3", "s4", "g4")}})
    first = rows[0]["half_generator_x"]
    common = max(
        (first[i:j] for i in range(len(first)) for j in range(i + 1, len(first) + 1)
         if all(first[i:j] in row["half_generator_x"] for row in rows[1:])),
        key=len,
    )
    result = {"assertion_tested": "Half-generator coordinates and shared hex suffix on four named k1 curves",
              "method": "OpenSSL explicit domain parameters; independent affine scalar multiplication; double(H)=G and nG=O",
              "rows": rows, "longest_common_hex_substring": common,
              "common_substring_bits": 4 * len(common),
              "nonclaim": "No relation to unknown Bitcoin puzzle scalars follows from generator coordinate similarity"}
    out = ROOT / "output" / "half_generator_cross_curve_20261020.json"
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(out)
    for row in rows:
        print(row["curve"], "x(H)=", row["half_generator_x"], "bits=", row["x_bits"])
    print("shared substring:", common)


if __name__ == "__main__":
    main()
