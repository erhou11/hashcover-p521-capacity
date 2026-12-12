#!/usr/bin/env python3
"""Check Maxwell's opt-in flag idea for P-521 keys (Delving t/3559 post 12):

  "521 is congruent to 1 mod 8, with a sign there is 6 bits remaining for flags"

Two separate facts are involved and the script tests both:

1. ARITHMETIC. A P-521 coordinate is a 66-byte field (528 bits). Because the field
   size 2^521 has a bit length of 521 = 1 (mod 8), the first byte of a 66-byte X
   holds exactly one significant bit and 7 unused ones. Keeping one bit for the
   y-sign leaves 6 flag bits. Measured on N random keys: the top 7 bits of X are
   always zero, i.e. X < 2^521.
2. ENCODING. SEC1 compressed encoding is 0x02/0x03 || X (67 bytes). Setting a flag
   bit makes X >= 2^521 > p, so the 66-byte string is no longer a canonical
   coordinate and a standard SEC1 parser must reject it: a flagged key is a
   Bitcoin-specific encoding, not a SEC1 one. Masking the flag bits recovers X.

Also reports the value of p mod 8 and p mod 4 (the field-arithmetic side), to show
that 521 = 1 (mod 8) is about the *bit length* and has nothing to do with p, which
is 7 (mod 8) and 3 (mod 4).

Run: python3 p521_flag.py
"""
import os

from cryptography.hazmat.primitives.asymmetric import ec

p = 2**521 - 1
N_KEYS = 1000


def main():
    print(f"p = 2^521 - 1; p mod 8 = {p % 8}; p mod 4 = {p % 4}; 521 mod 8 = {521 % 8}")
    print(f"66 bytes = {66*8} bits; X < 2^521 -> {66*8 - 521} leading zero bits")

    maxbits = 0
    flagged_above_p = 0
    roundtrip_ok = 0
    for _ in range(N_KEYS):
        priv = ec.generate_private_key(ec.SECP521R1())
        nums = priv.public_key().public_numbers()
        x = nums.x
        maxbits = max(maxbits, x.bit_length())
        # SEC1 compressed: 0x02 if y even else 0x03, then X as 66 bytes big-endian
        sec1 = bytes([2 + (nums.y & 1)]) + x.to_bytes(66, "big")
        assert len(sec1) == 67 and int.from_bytes(sec1[1:], "big") == x
        # set the 6 flag bits Maxwell points at (bits 522..527, 1-indexed from 0)
        flagged = x | (0b111111 << 521)
        encoded = flagged.to_bytes(66, "big")
        if flagged > p:
            flagged_above_p += 1
        # masking recovers the canonical X, and the point is unchanged
        if int.from_bytes(encoded, "big") & ((1 << 521) - 1) == x:
            roundtrip_ok += 1

    print(f"random keys: {N_KEYS}; max X bit length seen: {maxbits} "
          f"(<= 521 required)")
    print(f"keys whose flagged encoding exceeds p (i.e. is not a canonical SEC1 X): "
          f"{flagged_above_p}/{N_KEYS}")
    print(f"flag-mask round trips: {roundtrip_ok}/{N_KEYS}")

    # what a standard parser sees: first byte of the X field with flags set
    print("\nexample encodings (X field only, 66 bytes):")
    priv = ec.generate_private_key(ec.SECP521R1())
    x = priv.public_key().public_numbers().x
    print(f"  canonical X      : {x.to_bytes(66,'big').hex()}")
    print(f"  with 6 flag bits : {(x | (0b111111<<521)).to_bytes(66,'big').hex()}")
    print(f"  first-byte value : canonical 0x{x.to_bytes(66,'big')[0]:02x} "
          f"-> flagged 0x{((x | (0b111111<<521)).to_bytes(66,'big'))[0]:02x}")

    # how many flag states, and what a hybrid key does to them
    print("\nflag capacity: 6 bits = 64 states per key; in a P-521+secp256k1 hybrid "
          "the secp256k1 key is 33 bytes with no spare bits, so any flags must live "
          "in the P-521 half or in a separate scheme byte.")


if __name__ == "__main__":
    main()
