"""BIP39/BIP32 address derivation for weak-entropy wallet research."""

from __future__ import annotations

import hashlib
import hmac
import struct
from functools import lru_cache
from pathlib import Path

from kangaroo_solver.secp256k1 import N, compress_pubkey, scalar_mul


def priv_to_pub_compressed(priv: bytes) -> bytes:
    k = int.from_bytes(priv, "big") % N
    pt = scalar_mul(k)
    if pt is None:
        raise ValueError("invalid private key")
    return bytes.fromhex(compress_pubkey(pt))

BIP39_WORDS_PATH = Path(__file__).resolve().parent / "assets" / "bip39_english.txt"
FALLBACK_WORDLIST = Path("/tmp/MilkSad/english.txt")


@lru_cache(maxsize=1)
def wordlist() -> list[str]:
    for path in (BIP39_WORDS_PATH, FALLBACK_WORDLIST):
        if path.exists():
            return [w.strip() for w in path.read_text().splitlines() if w.strip()]
    raise FileNotFoundError("BIP39 english wordlist not found")


def ripemd160(data: bytes) -> bytes:
    return hashlib.new("ripemd160", data).digest()


def b58encode(payload: bytes) -> str:
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    n = int.from_bytes(payload, "big")
    chars: list[str] = []
    while n:
        n, r = divmod(n, 58)
        chars.append(alphabet[r])
    pad = len(payload) - len(payload.lstrip(b"\x00"))
    return alphabet[0] * pad + "".join(reversed(chars))


def b58check(version: int, payload: bytes) -> str:
    ver = bytes([version]) + payload
    chk = hashlib.sha256(hashlib.sha256(ver).digest()).digest()[:4]
    return b58encode(ver + chk)


def p2pkh_from_privkey(priv: bytes) -> str:
    pub = priv_to_pub_compressed(priv)
    h160 = ripemd160(hashlib.sha256(pub).digest())
    return b58check(0x00, h160)


def p2sh_p2wpkh_from_privkey(priv: bytes) -> str:
    pub = priv_to_pub_compressed(priv)
    wp = ripemd160(hashlib.sha256(pub).digest())
    redeem = bytes([0x00, 0x14]) + wp
    return b58check(0x05, ripemd160(hashlib.sha256(redeem).digest()))


def bech32_p2wpkh_from_privkey(priv: bytes, hrp: str = "bc") -> str:
    pub = priv_to_pub_compressed(priv)
    wp = ripemd160(hashlib.sha256(pub).digest())
    return _bech32_encode(hrp, 0, wp)


def _bech32_polymod(values: list[int]) -> int:
    generators = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]
    chk = 1
    for v in values:
        b = chk >> 25
        chk = ((chk & 0x1FFFFFF) << 5) ^ v
        for i in range(5):
            if (b >> i) & 1:
                chk ^= generators[i]
    return chk


def _bech32_hrp_expand(hrp: str) -> list[int]:
    return [ord(x) >> 5 for x in hrp] + [0] + [ord(x) & 31 for x in hrp]


def _bech32_encode(hrp: str, witver: int, witprog: bytes) -> str:
    charset = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"

    def convertbits(data: bytes, frombits: int, tobits: int, pad: bool = True) -> list[int]:
        acc, bits, ret = 0, 0, []
        maxv = (1 << tobits) - 1
        for b in data:
            acc = (acc << frombits) | b
            bits += frombits
            while bits >= tobits:
                bits -= tobits
                ret.append((acc >> bits) & maxv)
        if pad and bits:
            ret.append((acc << (tobits - bits)) & maxv)
        return ret

    data = [witver] + convertbits(witprog, 8, 5)
    combined = _bech32_hrp_expand(hrp) + data
    polymod = _bech32_polymod(combined + [0, 0, 0, 0, 0, 0]) ^ 1
    checksum = [(polymod >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(charset[d] for d in data + checksum)


def entropy_to_mnemonic(entropy: bytes) -> str:
    ent_bits = len(entropy) * 8
    h = hashlib.sha256(entropy).digest()
    bits = (
        bin(int.from_bytes(entropy, "big"))[2:].zfill(ent_bits)
        + bin(int.from_bytes(h, "big"))[2:].zfill(256)[: ent_bits // 32]
    )
    words = wordlist()
    n = ent_bits // 32 + ent_bits // 32 // 32  # words = ent/32 + checksum bits/11
    n_words = len(bits) // 11
    return " ".join(words[int(bits[11 * i : 11 * (i + 1)], 2)] for i in range(n_words))


def mnemonic_to_seed(mnemonic: str, passphrase: str = "") -> bytes:
    salt = ("mnemonic" + passphrase).encode("utf-8")
    return hashlib.pbkdf2_hmac("sha512", mnemonic.encode("utf-8"), salt, 2048)


def _hmac_sha512(key: bytes, data: bytes) -> bytes:
    return hmac.new(key, data, hashlib.sha512).digest()


def _ckd_priv(k: bytes, c: bytes, index: int) -> tuple[bytes, bytes]:
    if index & 0x80000000:
        data = b"\x00" + k + struct.pack(">I", index)
    else:
        pub = priv_to_pub_compressed(k)
        data = pub + struct.pack(">I", index)
    i = _hmac_sha512(c, data)
    il, ir = i[:32], i[32:]
    child = (int.from_bytes(il, "big") + int.from_bytes(k, "big")) % N
    return child.to_bytes(32, "big"), ir


def derive_path(seed: bytes, path: str) -> bytes:
    if not path.startswith("m/"):
        raise ValueError(path)
    i = _hmac_sha512(b"Bitcoin seed", seed)
    k, c = i[:32], i[32:]
    for part in path[2:].split("/"):
        hardened = part.endswith("'") or part.endswith("h")
        idx = int(part.rstrip("'h"))
        if hardened:
            idx |= 0x80000000
        k, c = _ckd_priv(k, c, idx)
    return k


def milksad_addresses(
    seed_u32: int,
    *,
    receive_count: int = 1,
    change_count: int = 0,
) -> dict[str, str]:
    """Derive Milk Sad wallet addresses from libbitcoin bx seed (CVE-2023-39910).

    Default: account 0, first receive address for BIP44/49/84.
    Set receive_count/change_count > 1 to expand the gap-limit style set.
    """
    from weak_entropy_prng import libbitcoin_v36_entropy

    entropy = libbitcoin_v36_entropy(seed_u32)
    mnemonic = entropy_to_mnemonic(entropy)
    bseed = mnemonic_to_seed(mnemonic)
    addrs: dict[str, str] = {"mnemonic_prefix": " ".join(mnemonic.split()[:3])}

    specs = (
        ("bip44", "44'", p2pkh_from_privkey),
        ("bip49", "49'", p2sh_p2wpkh_from_privkey),
        ("bip84", "84'", bech32_p2wpkh_from_privkey),
    )
    for label, purpose, formatter in specs:
        for chain, count in ((0, receive_count), (1, change_count)):
            for idx in range(count):
                path = f"m/{purpose}/0'/0'/{chain}/{idx}"
                priv = derive_path(bseed, path)
                if chain == 0 and idx == 0:
                    if label == "bip44":
                        key = "bip44_p2pkh"
                    elif label == "bip49":
                        key = "bip49_p2sh"
                    else:
                        key = "bip84_bech32"
                else:
                    key = f"{label}_c{chain}_{idx}"
                addrs[key] = formatter(priv)
    return addrs


def phpcoinaddress_p2pkh(seed_u32: int) -> str:
    from weak_entropy_prng import phpcoinaddress_privkey

    priv = phpcoinaddress_privkey(seed_u32)
    # secp256k1 order check — skip invalid (first byte 0xff case)
    if int.from_bytes(priv, "big") >= N:
        priv = (int.from_bytes(priv, "big") % N).to_bytes(32, "big")
    return p2pkh_from_privkey(priv)


def raw_entropy_p2pkh(entropy: bytes) -> str:
    k = int.from_bytes(entropy, "big") % N
    if k == 0:
        k = 1
    return p2pkh_from_privkey(k.to_bytes(32, "big"))
