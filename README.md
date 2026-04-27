# Multi-Factor Authentication System from Scratch Using TOTP

This project is a working Flask web application for a CPS3498 security demo. It implements email/password login, TOTP-based multi-factor authentication, QR code enrollment for Google Authenticator, recovery codes, and a +/-1 time-window tolerance for clock drift.

## Run the project

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask --app totp_mfa_app run --debug
```

Open `http://127.0.0.1:5000`.

## Demo flow

1. Create an account with an email address and password.
2. Scan the QR code with Google Authenticator.
3. Enter the current 6-digit TOTP code to enable MFA.
4. Save the recovery codes.
5. Log out, log in again, and verify with either a TOTP code or a recovery code.

## Security features

- Passwords are stored with Werkzeug password hashing.
- TOTP codes are generated from scratch using HMAC-SHA1 and 30-second time steps.
- Verification accepts the previous, current, or next time step to handle small clock drift.
- Recovery codes are displayed once and stored only as SHA-256 hashes.
- SQLite stores user records, TOTP secrets, and recovery code state.
