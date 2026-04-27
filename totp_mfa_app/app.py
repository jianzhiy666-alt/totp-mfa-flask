import hashlib
import sqlite3
import secrets
import re
import time
from io import BytesIO
from pathlib import Path

import qrcode
from flask import (
    Flask,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from .db import close_db, get_db, init_db
from .totp import generate_secret, provisioning_uri, verify_totp


EMAIL_RE = re.compile(r"^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$", re.IGNORECASE)


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY="dev-change-this-secret",
        DATABASE=str(Path(app.instance_path) / "mfa.sqlite"),
        TOTP_WINDOW=1,
        MAX_LOGIN_FAILURES=5,
        LOCKOUT_SECONDS=60,
    )

    if test_config:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    app.teardown_appcontext(close_db)

    with app.app_context():
        init_db()

    @app.get("/")
    def index():
        user = current_user()
        return render_template("index.html", user=user)

    @app.route("/register", methods=("GET", "POST"))
    def register():
        if request.method == "POST":
            email = normalize_email(request.form.get("email", ""))
            password = request.form.get("password", "")

            if not is_valid_email(email):
                flash("Enter a valid email address.", "error")
            elif len(password) < 8:
                flash("Password must be at least 8 characters.", "error")
            elif password != request.form.get("confirm_password", ""):
                flash("Passwords do not match.", "error")
            else:
                db = get_db()
                try:
                    password_hash = generate_password_hash(password)
                    secret = generate_secret()
                    if has_legacy_username_column():
                        db.execute(
                            "INSERT INTO users (username, email, password_hash, totp_secret) VALUES (?, ?, ?, ?)",
                            (email, email, password_hash, secret),
                        )
                    else:
                        db.execute(
                            "INSERT INTO users (email, password_hash, totp_secret) VALUES (?, ?, ?)",
                            (email, password_hash, secret),
                        )
                    db.commit()
                except sqlite3.IntegrityError:
                    flash("An account with that email already exists.", "error")
                else:
                    user = db.execute(
                        "SELECT * FROM users WHERE email = ?", (email,)
                    ).fetchone()
                    log_security_event(user["id"], email, "account_created", "Email account registered")
                    session.clear()
                    session["setup_user_id"] = user["id"]
                    flash("Account created. Scan the QR code to enable MFA.", "success")
                    return redirect(url_for("setup_mfa"))

        return render_template("register.html", user=current_user())

    @app.route("/setup-mfa", methods=("GET", "POST"))
    def setup_mfa():
        user = require_setup_user()
        if not user:
            return redirect(url_for("login"))

        if request.method == "POST":
            code = request.form.get("code", "").strip()
            if verify_totp(user["totp_secret"], code, app.config["TOTP_WINDOW"]):
                recovery_codes = create_recovery_codes(user["id"])
                get_db().execute(
                    "UPDATE users SET mfa_enabled = 1 WHERE id = ?", (user["id"],)
                )
                get_db().commit()
                session.clear()
                session["user_id"] = user["id"]
                session["new_recovery_codes"] = recovery_codes
                flash("MFA is enabled. Save your recovery codes now.", "success")
                return redirect(url_for("recovery_codes"))
            flash("The authenticator code was not accepted.", "error")

        uri = provisioning_uri(user["email"], user["totp_secret"])
        return render_template("setup_mfa.html", user=user, qr_uri=uri)

    @app.route("/login", methods=("GET", "POST"))
    def login():
        if request.method == "POST":
            email = normalize_email(request.form.get("email", ""))
            password = request.form.get("password", "")
            locked_until = get_locked_until(email)

            if locked_until:
                seconds_left = max(1, int(locked_until - time_now()))
                log_security_event(None, email or "unknown", "login_locked", f"Locked account attempted login; {seconds_left}s remaining")
                flash(f"Too many failed attempts. Try again in {seconds_left} seconds.", "error")
                return render_template("login.html", user=current_user())

            user = get_db().execute(
                "SELECT * FROM users WHERE email = ?", (email,)
            ).fetchone()

            if user and check_password_hash(user["password_hash"], password):
                reset_login_failures(email)
                log_security_event(user["id"], email, "password_success", "Password accepted; MFA required")
                session.clear()
                if user["mfa_enabled"]:
                    session["pending_user_id"] = user["id"]
                    return redirect(url_for("verify_mfa"))
                session["setup_user_id"] = user["id"]
                flash("Finish MFA setup before accessing the account.", "info")
                return redirect(url_for("setup_mfa"))

            record_login_failure(email)
            log_security_event(user["id"] if user else None, email or "unknown", "password_failed", "Invalid email or password")
            flash("Invalid email or password.", "error")

        return render_template("login.html", user=current_user())

    @app.route("/verify", methods=("GET", "POST"))
    def verify_mfa():
        user = require_pending_user()
        if not user:
            return redirect(url_for("login"))

        if request.method == "POST":
            code = request.form.get("code", "").strip()
            recovery_code = request.form.get("recovery_code", "").strip()

            if code and verify_totp(user["totp_secret"], code, app.config["TOTP_WINDOW"]):
                complete_login(user["id"])
                log_security_event(user["id"], user["email"], "totp_success", "TOTP code accepted")
                flash("Login successful.", "success")
                return redirect(url_for("dashboard"))

            if recovery_code and use_recovery_code(user["id"], recovery_code):
                complete_login(user["id"])
                log_security_event(user["id"], user["email"], "recovery_code_used", "Recovery code accepted")
                flash("Recovery code accepted. Generate new codes soon.", "success")
                return redirect(url_for("dashboard"))

            log_security_event(user["id"], user["email"], "totp_failed", "Invalid TOTP or recovery code")
            flash("Verification failed. Try the current code or a recovery code.", "error")

        return render_template("verify.html", user=user)

    @app.get("/dashboard")
    def dashboard():
        user = current_user()
        if not user:
            return redirect(url_for("login"))

        remaining = get_db().execute(
            "SELECT COUNT(*) AS count FROM recovery_codes WHERE user_id = ? AND used_at IS NULL",
            (user["id"],),
        ).fetchone()["count"]
        last_login = get_db().execute(
            """
            SELECT created_at FROM security_events
            WHERE user_id = ? AND event_type IN ('totp_success', 'recovery_code_used')
            ORDER BY created_at DESC LIMIT 1
            """,
            (user["id"],),
        ).fetchone()
        recent_events = recent_security_events(user["id"], limit=5)
        return render_template(
            "dashboard.html",
            user=user,
            remaining=remaining,
            last_login=last_login,
            recent_events=recent_events,
        )

    @app.get("/security-log")
    def security_log():
        user = current_user()
        if not user:
            return redirect(url_for("login"))

        events = recent_security_events(user["id"], limit=25)
        return render_template("security_log.html", user=user, events=events)

    @app.route("/recovery-codes", methods=("GET", "POST"))
    def recovery_codes():
        user = current_user()
        if not user:
            return redirect(url_for("login"))

        codes = session.pop("new_recovery_codes", None)
        if request.method == "POST":
            codes = create_recovery_codes(user["id"])
            session["new_recovery_codes"] = codes
            log_security_event(user["id"], user["email"], "recovery_codes_rotated", "Generated a new recovery code set")
            flash("New recovery codes generated. Old unused codes were replaced.", "success")
            return redirect(url_for("recovery_codes"))

        return render_template("recovery_codes.html", user=user, codes=codes)

    @app.get("/qr-code")
    def qr_code():
        user = require_setup_user()
        if not user:
            return redirect(url_for("login"))

        img = qrcode.make(provisioning_uri(user["email"], user["totp_secret"]))
        buffer = BytesIO()
        img.save(buffer, format="PNG")
        return app.response_class(buffer.getvalue(), mimetype="image/png")

    @app.post("/logout")
    def logout():
        session.clear()
        flash("You have been logged out.", "info")
        return redirect(url_for("index"))

    @app.cli.command("init-db")
    def init_db_command():
        init_db()
        print("Initialized the database.")

    return app


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def require_setup_user():
    user_id = session.get("setup_user_id")
    if not user_id:
        return None
    return get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def require_pending_user():
    user_id = session.get("pending_user_id")
    if not user_id:
        return None
    return get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def complete_login(user_id: int) -> None:
    session.clear()
    session["user_id"] = user_id


def normalize_email(value: str) -> str:
    return value.strip().lower()


def is_valid_email(value: str) -> bool:
    return bool(value and EMAIL_RE.fullmatch(value))


def has_legacy_username_column() -> bool:
    columns = {row["name"] for row in get_db().execute("PRAGMA table_info(users)").fetchall()}
    return "username" in columns


def time_now() -> float:
    return time.time()


def get_locked_until(email: str) -> float | None:
    if not email:
        return None
    row = get_db().execute(
        "SELECT locked_until FROM login_attempts WHERE email = ?",
        (email,),
    ).fetchone()
    if not row or not row["locked_until"]:
        return None
    if row["locked_until"] > time_now():
        return row["locked_until"]
    reset_login_failures(email)
    return None


def record_login_failure(email: str) -> None:
    if not email:
        return
    db = get_db()
    row = db.execute(
        "SELECT failed_count FROM login_attempts WHERE email = ?",
        (email,),
    ).fetchone()
    failed_count = (row["failed_count"] if row else 0) + 1
    locked_until = None
    if failed_count >= current_app.config["MAX_LOGIN_FAILURES"]:
        locked_until = time_now() + current_app.config["LOCKOUT_SECONDS"]

    db.execute(
        """
        INSERT INTO login_attempts (email, failed_count, locked_until, updated_at)
        VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(email) DO UPDATE SET
            failed_count = excluded.failed_count,
            locked_until = excluded.locked_until,
            updated_at = CURRENT_TIMESTAMP
        """,
        (email, failed_count, locked_until),
    )
    db.commit()


def reset_login_failures(email: str) -> None:
    if not email:
        return
    db = get_db()
    db.execute("DELETE FROM login_attempts WHERE email = ?", (email,))
    db.commit()


def log_security_event(user_id: int | None, email: str, event_type: str, details: str = "") -> None:
    db = get_db()
    db.execute(
        """
        INSERT INTO security_events (user_id, email, event_type, details, ip_address, user_agent)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            normalize_email(email) or "unknown",
            event_type,
            details,
            request.headers.get("X-Forwarded-For", request.remote_addr or ""),
            request.headers.get("User-Agent", "")[:180],
        ),
    )
    db.commit()


def recent_security_events(user_id: int, limit: int = 10):
    return get_db().execute(
        """
        SELECT * FROM security_events
        WHERE user_id = ?
        ORDER BY created_at DESC, id DESC
        LIMIT ?
        """,
        (user_id, limit),
    ).fetchall()


def create_recovery_codes(user_id: int) -> list[str]:
    db = get_db()
    db.execute("DELETE FROM recovery_codes WHERE user_id = ?", (user_id,))
    codes = [f"{secrets.token_hex(4)}-{secrets.token_hex(4)}" for _ in range(8)]
    for code in codes:
        db.execute(
            "INSERT INTO recovery_codes (user_id, code_hash) VALUES (?, ?)",
            (user_id, hash_recovery_code(code)),
        )
    db.commit()
    return codes


def use_recovery_code(user_id: int, code: str) -> bool:
    code_hash = hash_recovery_code(code)
    db = get_db()
    row = db.execute(
        """
        SELECT id FROM recovery_codes
        WHERE user_id = ? AND code_hash = ? AND used_at IS NULL
        """,
        (user_id, code_hash),
    ).fetchone()
    if not row:
        return False
    db.execute("UPDATE recovery_codes SET used_at = CURRENT_TIMESTAMP WHERE id = ?", (row["id"],))
    db.commit()
    return True


def hash_recovery_code(code: str) -> str:
    normalized = code.strip().lower().encode("utf-8")
    return hashlib.sha256(normalized).hexdigest()
