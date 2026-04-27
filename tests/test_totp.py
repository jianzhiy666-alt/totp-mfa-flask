from totp_mfa_app.totp import generate_totp, verify_totp


def test_totp_matches_rfc_6238_sha1_vector():
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert generate_totp(secret, 59) == "287082"


def test_verify_totp_accepts_adjacent_time_window():
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    previous_code = generate_totp(secret, 30)
    assert verify_totp(secret, previous_code, window=1, at_time=60)


def test_verify_totp_rejects_invalid_format():
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert not verify_totp(secret, "abc123", at_time=59)
