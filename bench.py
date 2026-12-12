#!/usr/bin/env python3
"""Benchmark: P-521 (secp521r1) vs secp256k1 on the CPU this runs on.

Three independent measurements:
  A. OpenSSL 3.5.7 through `cryptography` 50.0.2: P-521 ECDSA keygen/sign/verify,
     secp256k1 ECDSA sign/verify (same library, same code path), plus
     libsecp256k1 BIP-340 Schnorr through `coincurve` 21.0.0.
  B. Pure-python `ecdsa` 0.19.2: NIST521p vs SECP256k1, ECDSA sign/verify.
     Same interpreter, same algorithm -> a clean curve-to-curve ratio.
  C. hashlib SHA-256 / SHAKE256 throughput, to convert SHA-256 compression
     counts (SHRINCS spec) into wall-clock and to convert EC verify time into
     "SHA-256-compression equivalents" the way the SHRINCS BIP does.

Run:  python3 bench.py [iterations]
"""
import hashlib
import os
import platform
import sys
import time

N = int(sys.argv[1]) if len(sys.argv) > 1 else 300
MSG = b"AIBTC bounty mxe8atz6715f494bf979 benchmark message"
MSG32 = hashlib.sha256(MSG).digest()


def cpu_name():
    try:
        for line in open("/proc/cpuinfo"):
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown CPU"


def timed(label, fn, n=N):
    # warm up
    fn()
    t0 = time.perf_counter()
    for _ in range(n):
        fn()
    dt = time.perf_counter() - t0
    us = dt / n * 1e6
    print(f"{label:<46} {us:9.1f} us/op   ({n} ops)")
    return us


def block_a():
    print("\n== A. OpenSSL 3.5.7 (cryptography 50.0.2) + libsecp256k1 (coincurve 21.0.0)")
    from cryptography.hazmat.primitives.asymmetric import ec, utils
    from cryptography.hazmat.primitives import hashes
    import coincurve

    res = {}
    for curve, cname, hname in [
        (ec.SECP521R1(), "P-521 (secp521r1) ECDSA", "SHA-512"),
        (ec.SECP256K1(), "secp256k1 ECDSA", "SHA-256"),
    ]:
        priv = ec.generate_private_key(curve)
        pub = priv.public_key()
        digest = hashes.SHA512() if cname.startswith("P-521") else hashes.SHA256()
        sig = priv.sign(MSG, ec.ECDSA(digest))
        # keygen
        res[cname + " keygen"] = timed(
            f"{cname}: keygen", lambda: ec.generate_private_key(curve), max(50, N // 4)
        )
        res[cname + " sign"] = timed(
            f"{cname}: sign  ({hname})", lambda: priv.sign(MSG, ec.ECDSA(digest))
        )
        res[cname + " verify"] = timed(
            f"{cname}: verify",
            lambda: pub.verify(sig, MSG, ec.ECDSA(digest)),
        )
        # sizes, for the record
        nums = utils.decode_dss_signature(sig)
        res[cname + " sig_bytes"] = len(sig)
        res[cname + " key_bytes_raw"] = priv.private_numbers().private_value.bit_length()
        res[cname + " sig_r_bits"] = nums[0].bit_length()
        res[cname + " sig_s_bits"] = nums[1].bit_length()

    # libsecp256k1 BIP-340 Schnorr
    sk = hashlib.sha256(b"bench").digest()
    pk = coincurve.PublicKey.from_valid_secret(sk).format()
    sig64 = coincurve.PrivateKey(sk).sign_schnorr(MSG32)
    res["secp256k1 Schnorr sign"] = timed(
        "secp256k1 BIP-340 Schnorr: sign",
        lambda: coincurve.PrivateKey(sk).sign_schnorr(MSG32),
    )
    res["secp256k1 Schnorr verify"] = timed(
        "secp256k1 BIP-340 Schnorr: verify",
        lambda: coincurve.PublicKeyXOnly(pk[1:]).verify(sig64, MSG32),
    )
    return res


def block_b():
    print("\n== B. Pure-python `ecdsa` 0.19.2, same code both curves")
    import ecdsa

    res = {}
    for curve, name, h in [
        (ecdsa.NIST521p, "P-521", hashlib.sha512),
        (ecdsa.SECP256k1, "secp256k1", hashlib.sha256),
    ]:
        sk = ecdsa.SigningKey.generate(curve=curve, hashfunc=h)
        vk = sk.get_verifying_key()
        sig = sk.sign_deterministic(MSG, hashfunc=h)
        n = max(30, N // 6)
        res[name + " sign"] = timed(f"{name}: sign_deterministic", lambda: sk.sign_deterministic(MSG, hashfunc=h), n)
        res[name + " verify"] = timed(f"{name}: verify", lambda: vk.verify(sig, MSG, hashfunc=h), n)
        res[name + " keygen"] = timed(f"{name}: keygen", lambda: ecdsa.SigningKey.generate(curve=curve, hashfunc=h), n)
        res[name + " sig_bytes"] = len(sig)
    return res


def block_c():
    print("\n== C.hashlib SHA-256 / SHAKE256 throughput")
    res = {}
    data = os.urandom(64)
    n = 200000
    t0 = time.perf_counter()
    for _ in range(n):
        hashlib.sha256(data).digest()
    dt = time.perf_counter() - t0
    per = dt / n
    # A 64-byte message -> 2 compressions (padding one block + length block)
    print(f"sha256(64 B): {per*1e6:.3f} us  -> {per/2*1e9:.1f} ns per compression (2 compressions/msg)")
    res["sha256_64B_us"] = per * 1e6
    res["sha256_compression_ns"] = per / 2 * 1e9
    big = os.urandom(1 << 20)
    t0 = time.perf_counter()
    hashlib.sha256(big).digest()
    mbps = 1 / (time.perf_counter() - t0)
    print(f"sha256 1 MiB: {mbps:.1f} MiB/s = {mbps*2**20/64/1e6:.2f} M compressions/s")
    res["sha256_mib_s"] = mbps
    res["sha256_compr_s"] = mbps * 2**20 / 64
    t0 = time.perf_counter()
    for _ in range(20000):
        hashlib.shake_256(data).digest(66)
    print(f"shake256(64 B -> 66 B): {(time.perf_counter()-t0)/20000*1e6:.3f} us")
    return res


if __name__ == "__main__":
    print(f"CPU: {cpu_name()}")
    print(f"nproc: {os.cpu_count()}  python: {platform.python_version()}  platform: {platform.platform()}")
    a = block_a()
    b = block_b()
    c = block_c()
    print("\n== derived")
    p521v = a["P-521 (secp521r1) ECDSA verify"]
    k1v = a["secp256k1 ECDSA verify"]
    schn = a["secp256k1 Schnorr verify"]
    comp_ns = c["sha256_compression_ns"]
    print(f"P-521 ECDSA verify / secp256k1 ECDSA verify (OpenSSL) = {p521v/k1v:.2f}x")
    print(f"P-521 ECDSA verify / secp256k1 Schnorr verify (libsecp) = {p521v/schn:.2f}x")
    print(f"P-521 verify in SHA-256 compressions = {p521v*1e3/comp_ns:.0f} (measured)")
    print(f"secp256k1 Schnorr verify in compressions = {schn*1e3/comp_ns:.0f} (measured; SHRINCS BIP quotes 127)")
    print(f"python-ecdsa P-521 verify / secp256k1 verify = {b['P-521 verify']/b['secp256k1 verify']:.2f}x")
    print(f"python-ecdsa P-521 sign   / secp256k1 sign   = {b['P-521 sign']/b['secp256k1 sign']:.2f}x")
    print("\nraw:", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in {**a, **b, **c}.items()})
