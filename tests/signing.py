"""Aláírás a tesztekhez, nyilvános prímekből képzett kulccsal. Éles kiadáshoz nem jó."""

import base64
import hashlib

import release_signature

_P, _Q = 2**1279 - 1, 2**2203 - 1
MODULUS = _P * _Q
_PRIVATE = pow(65537, -1, (_P - 1) * (_Q - 1))


def sign(app, version, file, sha256):
    digest = hashlib.sha256(release_signature.signed_text(app, version, file, sha256)).digest()
    size = (MODULUS.bit_length() + 7) // 8
    tail = b"\x00" + release_signature._SHA256_PREFIX + digest
    block = b"\x00\x01" + b"\xff" * (size - 2 - len(tail)) + tail
    value = pow(int.from_bytes(block, "big"), _PRIVATE, MODULUS)
    return base64.b64encode(value.to_bytes(size, "big")) + b"\n"
