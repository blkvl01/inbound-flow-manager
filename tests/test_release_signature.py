"""A beépített éles kulcs próbája egy már kiadott verzió nyilvános aláírásával."""

import base64
import unittest

import release_signature


RELEASE = {
    "app": "inbound-flow-manager",
    "version": "0.1.22",
    "file": "FlowManager.exe",
    "sha256": "155082ff6839b3081c35061b60ca1a27d60fbc588533139b0e3a90001f5e8c73",
}
SIGNATURE = (
    "HB1XBo6UISEaGEXnqaWrH9SharklFoJnlpgdaNgr8lkrz96LBodsQoL2yw4Ym/16uNJHrpL0m778illSToeKwu+ceZq+2ROE"
    "JKGSXreGWuxG1E8X3T+JUKC33U/8WoSq8PgHlkhOVGmTi6bYkK2DjR4aRc8WFL0OQHR6mzbeWNup8kt4qR16e35dULL8zekL"
    "5SaXxcY3eqNgnEHm5hsXhdmGYKLcldjLsNJkpZB6GTM3vI03BRj493b22fWJDKslcYlnF4GT04CNFPdAp7y9EpEO67OEi+Vi"
    "WjpyNqqSw0woK5UV2yOYjMjnz8fjSYOHzCM10/9NpRcYoTpFanMbQRp8+nsW/nQj0nH9lI0k0Qcpla0x2W0aGizSgBcuQ15F"
    "Ppuw2hdF4Kt/gV+rQ6Zok615dN8u/e++Ecbot4sGz57Ykkg0HISaJlIzXaEl72HAM6dQUsYS3SOvRzdsBCTLb8poeV1yK/Mq"
    "eugIFpOzzQ27KaQXUQSc8mNSIQV9WyS0"
)


class ReleaseSignatureTests(unittest.TestCase):
    def test_published_release_is_valid(self):
        self.assertTrue(release_signature.signature_valid(SIGNATURE, **RELEASE))
        self.assertTrue(release_signature.signature_valid(SIGNATURE.encode() + b"\n", **{**RELEASE, "version": "v0.1.22"}))

    def test_any_changed_field_is_rejected(self):
        for field, value in (("app", "masik"), ("version", "99.0.0"), ("file", "Masik.exe"), ("sha256", "0" * 64)):
            with self.subTest(field=field):
                self.assertFalse(release_signature.signature_valid(SIGNATURE, **{**RELEASE, field: value}))

    def test_damaged_signature_is_rejected(self):
        raw = bytearray(base64.b64decode(SIGNATURE))
        raw[100] ^= 1
        damaged = [b"", b"AAAA", b"nem base64 \xff", base64.b64encode(raw), base64.b64encode(bytes(384)),
                   base64.b64encode(b"\xff" * 384), SIGNATURE[:-8], SIGNATURE * 10, "ékezet"]
        for signature in damaged:
            with self.subTest(signature=signature[:12]):
                self.assertFalse(release_signature.signature_valid(signature, **RELEASE))


if __name__ == "__main__":
    unittest.main()
