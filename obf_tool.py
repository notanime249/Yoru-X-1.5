#!/usr/bin/env python3
"""Yoru X encoder and decoder (obf_tool).

Implements the exact specification from the Yoru X obfuscation notes:
  - 90-character alphabet, 2 chars per source byte
  - LCG keystreams (48271 / 16807) mod 2^31-1
  - per-build S-box seeded by sbox_seed
  - rolling checksum chk = (chk * 131 + byte) mod (2^31-1)
"""
ALPHA = [33, 35, 36, 37, 38] + list(range(40, 92)) + list(range(93, 126))
assert len(ALPHA) == 90
ALPHA_CHARS = "".join(chr(c) for c in ALPHA)
CHAR_TO_IDX = {ch: i for i, ch in enumerate(ALPHA_CHARS)}
MOD = 2147483647


def make_sbox(seed):
    s = list(range(256))
    r = seed
    for i in range(256, 1, -1):
        r = (r * 48271 + 12345) % MOD
        j = (r // 65536) % i
        s[i - 1], s[j] = s[j], s[i - 1]
    inv = [0] * 256
    for i in range(256):
        inv[s[i]] = i
    return s, inv


def encode(data, k1, k2, sbox_seed):
    sbox, _ = make_sbox(sbox_seed)
    out = []
    r1, r2, chk = k1, k2, 0
    for i, byte in enumerate(data, 1):
        r1 = (r1 * 48271 + 12345) % MOD
        r2 = (r2 * 16807 + 12345) % MOD
        kk1 = (r1 // 65536) % 256
        kk2 = (r2 // 65536) % 256
        t = (byte + kk1 + (i % 251)) % 256
        pre = sbox[t]
        code = (pre + kk2) % 256
        a, b = divmod(code, 90)
        out.append(ALPHA_CHARS[a])
        out.append(ALPHA_CHARS[b])
        chk = (chk * 131 + byte) % MOD
    return "".join(out), chk


def decode(encoded, k1, k2, sbox_seed):
    _, inv = make_sbox(sbox_seed)
    if len(encoded) % 2 != 0:
        raise ValueError("payload length must be even")
    out = bytearray()
    r1, r2, chk = k1, k2, 0
    n = len(encoded) // 2
    for i in range(1, n + 1):
        a = CHAR_TO_IDX.get(encoded[2 * i - 2])
        b = CHAR_TO_IDX.get(encoded[2 * i - 1])
        if a is None or b is None:
            raise ValueError(f"bad payload character at index {2 * i - 2}")
        r1 = (r1 * 48271 + 12345) % MOD
        r2 = (r2 * 16807 + 12345) % MOD
        kk1 = (r1 // 65536) % 256
        kk2 = (r2 // 65536) % 256
        x = (a * 90 + b - kk2) % 256
        x = inv[x]
        x = (x - kk1 - (i % 251)) % 256
        chk = (chk * 131 + x) % MOD
        out.append(x)
    return bytes(out), chk


if __name__ == "__main__":
    import random
    raw = (b"print('yoru x self test')\n" * 50) + bytes(range(256))
    k1 = random.randrange(1, MOD)
    k2 = random.randrange(1, MOD)
    seed = random.randrange(1, MOD)
    enc, c1 = encode(raw, k1, k2, seed)
    dec, c2 = decode(enc, k1, k2, seed)
    assert dec == raw and c1 == c2
    print("obf_tool self test ok")
