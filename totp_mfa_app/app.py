import hashlib
import sqlite3
import secrets
import re
from io import BytesIO
from pathlib import Path

import qrcode
from flask import (
    Flask,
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
            else:
                db = get_db()
                try:
                    db.execute(
                        "INSERT INTO users (username, password_hash, totp_secret) VALUES (?, ?, ?)",
                        (email, generate_password_hash(password), generate_secret()),
                    )
                    db.commit()
                except sqlite3.IntegrityError:
                    flash("An account with that email already exists.", "error")
                else:
                    user = db.execute(
                        "SELECT * FROM users WHERE username = ?", (email,)
                    ).fetchone()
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

        uri = provisioning_uri(user["username"], user["totp_secret"])
        return render_template("setup_mfa.html", user=user, qr_uri=uri)

    @app.route("/login", methods=("GET", "POST"))
    def login():
        if request.method == "POST":
            email = normalize_email(request.form.get("email", ""))
            password = request.form.get("password", "")
            user = get_db().execute(
                "SELECT * FROM users WHERE username = ?", (email,)
            ).fetchone()

            if user and check_password_hash(user["password_hash"], password):
                session.clear()
                if user["mfa_enabled"]:
                    session["pending_user_id"] = user["id"]
                    return redirect(url_for("verify_mfa"))
                session["setup_user_id"] = user["id"]
                flash("Finish MFA setup before accessing the account.", "info")
                return redirect(url_for("setup_mfa"))

            flash("Invalid username or password.", "error")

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
                flash("Login successful.", "success")
                return redirect(url_for("dashboard"))

            if recovery_code and use_recovery_code(user["id"], recovery_code):
                complete_login(user["id"])
                flash("Recovery code accepted. Generate new codes soon.", "success")
                return redirect(url_for("dashboard"))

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
        return render_template("dashboard.html", user=user, remaining=remaining)

    @app.route("/recovery-codes", methods=("GET", "POST"))
    def recovery_codes():
        user = current_user()
        if not user:
            return redirect(url_for("login"))

        codes = session.pop("new_recovery_codes", None)
        if request.method == "POST":
            codes = create_recovery_codes(user["id"])
            session["new_recovery_codes"] = codes
            flash("New recovery codes generated. Old unused codes were replaced.", "success")
            return redirect(url_for("recovery_codes"))

        return render_template("recovery_codes.html", user=user, codes=codes)

    @app.get("/qr-code")
    def qr_code():
        user = require_setup_user()
        if not user:
            return redirect(url_for("login"))

        img = qrcode.make(provisioning_uri(user["username"], user["totp_secret"]))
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
