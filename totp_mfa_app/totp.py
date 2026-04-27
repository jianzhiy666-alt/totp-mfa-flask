import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote


TIME_STEP = 30
DIGITS = 6


def generate_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _decode_secret(secret: str) -> bytes:
    padding = "=" * ((8 - len(secret) % 8) % 8)
    return base64.b32decode(secret + padding, casefold=True)


def generate_totp(secret: str, for_time: int | None = None) -> str:
    timestamp = int(time.time() if for_time is None else for_time)
    counter = timestamp // TIME_STEP
    key = _decode_secret(secret)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(code_int % (10**DIGITS)).zfill(DIGITS)


def verify_totp(secret: str, code: str, window: int = 1, at_time: int | None = None) -> bool:
    if not code or not code.isdigit() or len(code) != DIGITS:
        return False

    timestamp = int(time.time() if at_time is None else at_time)
    for offset in range(-window, window + 1):
        expected = generate_totp(secret, timestamp + offset * TIME_STEP)
        if hmac.compare_digest(expected, code):
            return True
    return False


def provisioning_uri(username: str, secret: str, issuer: str = "CPS3498 MFA Demo") -> str:
    label = f"{issuer}:{username}"
    params = (
        f"secret={quote(secret)}"
        f"&issuer={quote(issuer)}"
        f"&algorithm=SHA1&digits={DIGITS}&period={TIME_STEP}"
    )
    return f"otpauth://totp/{quote(label)}?{params}"
