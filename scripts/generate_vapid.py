"""Generate a free VAPID keypair as single-line base64url strings (no newlines).

Usage:
    python scripts/generate_vapid.py
"""

from __future__ import annotations

import base64

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def _b64url_no_pad(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def generate_vapid_keys() -> tuple[str, str]:
    """Generate (public_key_b64url, private_key_b64url) on P-256 curve."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    private_num = private_key.private_numbers().private_value
    private_raw = private_num.to_bytes(32, byteorder="big")

    public_raw = private_key.public_key().public_bytes(
        encoding=Encoding.X962,
        format=PublicFormat.UncompressedPoint,
    )
    return _b64url_no_pad(public_raw), _b64url_no_pad(private_raw)


def main() -> None:
    public_key, private_key = generate_vapid_keys()
    print("=" * 72)
    print("AI Daily Radar — VAPID Keypair (Base64URL 1 dòng duy nhất)")
    print("=" * 72)
    print("\n1) Dán vào docs/config.js (trường VAPID_PUBLIC_KEY):")
    print(public_key)
    print("\n2) Dán vào GitHub Secrets -> VAPID_PRIVATE_KEY (KHÔNG chia sẻ công khai):")
    print(private_key)
    print("\n" + "=" * 72)


if __name__ == "__main__":
    main()
