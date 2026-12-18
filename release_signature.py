"""A kiadások aláírásának ellenőrzése a saját frissítőhöz.

A manifest SHA-256 értéke ugyanabból a kiadásból jön, mint az EXE, ezért aki az
egyiket kicseréli, a másikat is tudja. Az aláírás titkos kulcsa nincs a GitHubon.
Az aláírást a Program HUB tárolójának scripts/sign_release.py fájlja készíti.
Ugyanez a fájl van a CMR Programban, a Flow Managerben és a Manifest Szerkesztőben.
"""

from __future__ import annotations

import base64
import binascii
import hashlib


SIGNATURE_SUFFIX = ".sig"
SIGNATURE_LIMIT = 4096
_EXPONENT = 65537
_SHA256_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")


def _modulus(public_key: str) -> int:
    """Az RSA-3072 nyilvános kulcs modulusa; az exponens mindig 65537."""
    der = base64.b64decode(public_key)
    if not der.endswith(b"\x02\x03\x01\x00\x01"):
        raise ValueError("Váratlan nyilvános kulcs")
    return int.from_bytes(der[-389:-5], "big")


# Az első a kiadási kulcs, a második a tartalék, ha az első elveszne.
PUBLIC_KEYS = tuple(_modulus(key) for key in (
    """
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAszZmVV8MI2+QNyID0IKb
g5Z+cnO9VpCl6pgRJ2mVjdczQfbLiV3vovtlonJCz/I73hnUx+tTG2QQL1nHNW+D
WoNUrryClvKo/bg0NxD0/A5jzlyII9ITt8TXK+pXJ30QX1IB7ho0wXFrPkTC1PLu
D4jFHoDoKhvv0/WZCLygy2z6CQ1caArQ4hB1VB1r63mXgKltWrnVmYJYRchlFr7Y
RWs03ZAwWX7BB5dUPpFDDNfvVd2HQ5KP0hL2wVYmCJIDEEndQCQIdetLgTdCg5g9
gWGp+43OD8iEdnjW1qTTbn8A0CB70EdA0J23vkV+AdjohVc0cS68ZMVesbYxv5bV
VV6DnCpeTCVPCJv/DY6NDiCJwjTbtKinlF6CDv1rrLxblNTC9O2/AxUJC21TI1lI
2va19FZ8+oR86oVy0bQUqYkxY/38A2UDBsJVVi19DvCtFvURhbzUzTFuFcWDwrqS
ptpUN+iITYIIiD1rNOk0XF3BaTcWBEOkwlVZhiZNkSjnAgMBAAE=
    """,
    """
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAwXzLrzlx2MuC6QMG0FRl
XwV2y4aMGSbSu0lM4wTtv1Wb5q4LgBoQ3qG77Tr67DvyeMX82HghVqljgjhlwUQg
Zv2PYKpFgo7z2LFvttuw46tVyOjdpjXKmxMPyEM+xWtLRyLUAUvND/awm+CFEoEQ
T0fmNYrFwC7hh1sXQXt4v57Tp+cJGjgXBRk0sfaiSlJo4HxJZFCBfLcQ8jkFrAN0
zcST628NwKSabt6gZPUEYws2LoIFB0FbUIqo3p9j0cEb1VWxTTcGpT839k3JfEL1
SJqqv7GALfCMwKjWpT/xV3+bJOQqbs+aM0BdBzeusERFvosfNP2YbVUPsgkmfkhg
yJYZn9Myi6IP31a8ZSxCWfHfNaQYKnCHJl5HOtXQdpkk38wGJCWSWGfKBDMnaFmx
UDE4VvV4nolIbM8UO0ZE2yB3sFFpdIJw00YGEgaU2QoLC13XaKSIagRY0yqPQVcK
Lqa1Xv9desBRwfXLgiquukr7/PKFMjaoAkg2jWDrrQKFAgMBAAE=
    """,
))


def signed_text(app: str, version: str, file: str, sha256: str) -> bytes:
    """A program neve és a verzió is benne van, így más kiadás aláírása nem jó ide."""
    fields = [app, str(version).strip().removeprefix("v"), file, str(sha256).lower()]
    if any(not field or "\n" in field or "\r" in field for field in fields):
        raise ValueError("Hiányos kiadási adat")
    return "\n".join(["program-kiadas-v1", *fields]).encode("utf-8")


def signature_valid(signature: bytes | str, *, app: str, version: str, file: str, sha256: str) -> bool:
    """RSASSA-PKCS1-v1_5, SHA-256. A teljes blokkot hasonlítja, nem bontja ki."""
    try:
        if len(signature) > SIGNATURE_LIMIT:
            return False
        raw = base64.b64decode(signature.strip(), validate=True)
        digest = hashlib.sha256(signed_text(app, version, file, sha256)).digest()
    except (binascii.Error, ValueError):
        return False
    value = int.from_bytes(raw, "big")
    for modulus in PUBLIC_KEYS:
        size = (modulus.bit_length() + 7) // 8
        if len(raw) != size or value >= modulus:
            continue
        tail = b"\x00" + _SHA256_PREFIX + digest
        expected = b"\x00\x01" + b"\xff" * (size - 2 - len(tail)) + tail
        if pow(value, _EXPONENT, modulus).to_bytes(size, "big") == expected:
            return True
    return False
