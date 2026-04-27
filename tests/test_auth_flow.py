from pathlib import Path

from totp_mfa_app import create_app
from totp_mfa_app.db import get_db
from totp_mfa_app.totp import generate_totp


def test_email_password_totp_login_flow(tmp_path: Path):
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test",
            "DATABASE": str(tmp_path / "test.sqlite"),
        }
    )
    client = app.test_client()

    response = client.post(
        "/register",
        data={
            "email": "Student@Example.com",
            "password": "password123",
            "confirm_password": "password123",
        },
    )
    assert response.status_code == 302
    assert "/setup-mfa" in response.location

    with app.app_context():
        user = get_db().execute(
            "SELECT * FROM users WHERE email = ?", ("student@example.com",)
        ).fetchone()
        assert user is not None
        setup_code = generate_totp(user["totp_secret"])

    response = client.post("/setup-mfa", data={"code": setup_code})
    assert response.status_code == 302
    assert "/recovery-codes" in response.location

    client.post("/logout")
    response = client.post(
        "/login",
        data={"email": "student@example.com", "password": "password123"},
    )
    assert response.status_code == 302
    assert "/verify" in response.location

    with app.app_context():
        user = get_db().execute(
            "SELECT * FROM users WHERE email = ?", ("student@example.com",)
        ).fetchone()
        login_code = generate_totp(user["totp_secret"])

    response = client.post("/verify", data={"code": login_code}, follow_redirects=True)
    assert response.status_code == 200
    assert b"student@example.com passed password authentication" in response.data


def test_login_lockout_after_repeated_password_failures(tmp_path: Path):
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test",
            "DATABASE": str(tmp_path / "test.sqlite"),
            "MAX_LOGIN_FAILURES": 2,
            "LOCKOUT_SECONDS": 60,
        }
    )
    client = app.test_client()
    client.post(
        "/register",
        data={
            "email": "locked@example.com",
            "password": "password123",
            "confirm_password": "password123",
        },
    )

    for _ in range(2):
        client.post(
            "/login",
            data={"email": "locked@example.com", "password": "wrong-password"},
        )

    response = client.post(
        "/login",
        data={"email": "locked@example.com", "password": "password123"},
    )
    assert b"Too many failed attempts" in response.data
