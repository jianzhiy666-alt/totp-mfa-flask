from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_AUTO_SIZE
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[2]
SCREENSHOTS = ROOT / "presentation_assets" / "screenshots"
OUT = ROOT / "presentation_assets" / "proposal" / "MFA_TOTP_Detailed_Proposal.pptx"
GUIDE = ROOT / "presentation_assets" / "proposal" / "screenshot_guide.md"

BLUE = RGBColor(37, 99, 235)
NAVY = RGBColor(15, 23, 42)
MUTED = RGBColor(91, 110, 134)
LIGHT = RGBColor(246, 249, 253)
LINE = RGBColor(215, 226, 238)
GREEN = RGBColor(15, 138, 95)
RED = RGBColor(220, 38, 38)
WHITE = RGBColor(255, 255, 255)


def add_bg(slide, color=LIGHT):
    bg = slide.background
    bg.fill.solid()
    bg.fill.fore_color.rgb = color


def add_textbox(slide, text, left, top, width, height, size=24, bold=False, color=NAVY):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return box


def add_label(slide, text, left, top, width=Inches(2.6)):
    return add_textbox(slide, text.upper(), left, top, width, Inches(0.28), 10, True, BLUE)


def add_title(slide, title, subtitle=None):
    add_label(slide, "CPS3498 Proposal", Inches(0.65), Inches(0.45))
    add_textbox(slide, title, Inches(0.65), Inches(0.9), Inches(7.1), Inches(1.35), 38, True)
    if subtitle:
        add_textbox(slide, subtitle, Inches(0.68), Inches(2.1), Inches(6.5), Inches(0.72), 15, False, MUTED)


def add_bullets(slide, bullets, left, top, width, height, size=17):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    for i, bullet in enumerate(bullets):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = bullet
        p.level = 0
        p.font.size = Pt(size)
        p.font.color.rgb = NAVY
    return box


def add_screenshot(slide, filename, left, top, width, height):
    path = SCREENSHOTS / filename
    pic = slide.shapes.add_picture(str(path), left, top, width=width)
    if pic.height > height:
        pic.height = height
    pic.line.color.rgb = LINE
    pic.line.width = Pt(1)
    return pic


def add_card(slide, left, top, width, height, fill=WHITE):
    shape = slide.shapes.add_shape(1, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = LINE
    return shape


def slide_title(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide, WHITE)
    add_label(slide, "Proposal Presentation", Inches(0.7), Inches(0.65), Inches(3.4))
    add_textbox(slide, "Multi-Factor Authentication System from Scratch Using TOTP", Inches(0.7), Inches(1.15), Inches(7.0), Inches(2.4), 39, True)
    add_textbox(slide, "Email + Password Login | TOTP MFA | Recovery Codes | Security Audit Log", Inches(0.75), Inches(3.25), Inches(6.4), Inches(0.55), 15, False, MUTED)
    add_screenshot(slide, "01_home.png", Inches(7.55), Inches(1.1), Inches(5.1), Inches(4.1))
    add_textbox(slide, "Prepared for CPS3498", Inches(0.75), Inches(6.55), Inches(3.4), Inches(0.3), 12, False, MUTED)


def slide_menu(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_title(slide, "Presentation Menu", "A quick roadmap for the proposed MFA system.")
    items = [
        "1. Background and problem",
        "2. Project objectives",
        "3. System architecture",
        "4. Registration and MFA enrollment",
        "5. Login, lockout, and TOTP verification",
        "6. Recovery codes and audit logging",
        "7. Expected results and timeline",
    ]
    add_bullets(slide, items, Inches(0.9), Inches(3.0), Inches(5.4), Inches(3.4), 19)
    add_screenshot(slide, "08_dashboard_security_overview.png", Inches(7.15), Inches(1.45), Inches(5.3), Inches(4.8))


def slide_problem(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide, WHITE)
    add_title(slide, "Background and Problem Statement", "Password-only login is no longer enough for modern account security.")
    bullets = [
        "Passwords can be guessed, reused, phished, or leaked.",
        "If a password is compromised, an attacker can access the account without another barrier.",
        "Many developers use MFA tools without understanding the TOTP logic behind them.",
        "This project shows how MFA works internally and how it improves login security.",
    ]
    add_bullets(slide, bullets, Inches(0.9), Inches(2.8), Inches(5.3), Inches(3.2), 17)
    add_screenshot(slide, "05_email_login.png", Inches(7.1), Inches(1.75), Inches(5.4), Inches(4.25))


def slide_objectives(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_title(slide, "Project Objectives", "The deliverable is a working web application, not only a theory demo.")
    objectives = [
        "Use email and password as the first authentication factor.",
        "Hash passwords before storing them in SQLite.",
        "Generate a unique TOTP secret for each account.",
        "Create a QR code for Google Authenticator enrollment.",
        "Verify 6-digit TOTP codes with HMAC-SHA1 and 30-second steps.",
        "Support recovery codes, login lockout, and security logs.",
    ]
    add_bullets(slide, objectives, Inches(0.9), Inches(2.55), Inches(6.0), Inches(3.9), 16)
    add_screenshot(slide, "02_register.png", Inches(7.3), Inches(1.65), Inches(5.0), Inches(4.1))


def slide_architecture(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide, WHITE)
    add_title(slide, "Method and System Architecture", "Flask handles routing, SQLite stores state, and TOTP validation is implemented from scratch.")
    boxes = [
        ("Browser UI", "Email login, QR setup, TOTP checkpoint", 0.8, 3.05),
        ("Flask Backend", "Routes, sessions, validation, lockout", 4.45, 3.05),
        ("SQLite", "Users, recovery codes, attempts, audit log", 8.1, 3.05),
    ]
    for title, body, left, top in boxes:
        add_card(slide, Inches(left), Inches(top), Inches(3.0), Inches(1.35))
        add_textbox(slide, title, Inches(left + 0.25), Inches(top + 0.22), Inches(2.5), Inches(0.28), 18, True)
        add_textbox(slide, body, Inches(left + 0.25), Inches(top + 0.62), Inches(2.55), Inches(0.48), 12, False, MUTED)
    add_textbox(slide, "Register -> Secret -> QR Code -> Password Login -> TOTP Verify -> Dashboard", Inches(1.0), Inches(5.25), Inches(10.8), Inches(0.5), 21, True, BLUE)


def slide_registration(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_title(slide, "Registration and Email Identity", "The account is created with email, password, and password confirmation.")
    bullets = [
        "Email is normalized to lowercase before storage.",
        "Password and confirmation must match.",
        "Password hashes are stored instead of plaintext passwords.",
        "A unique TOTP secret is generated immediately after account creation.",
    ]
    add_bullets(slide, bullets, Inches(0.8), Inches(2.75), Inches(4.6), Inches(3.2), 16)
    add_screenshot(slide, "02_register.png", Inches(6.0), Inches(1.7), Inches(6.2), Inches(4.7))


def slide_enrollment(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide, WHITE)
    add_title(slide, "MFA Enrollment with QR Code", "The QR code encodes an otpauth:// URI compatible with Google Authenticator.")
    bullets = [
        "The server creates a per-user base32 secret.",
        "The QR code lets the authenticator app store the account secret.",
        "The user must enter a valid current code to enable MFA.",
    ]
    add_bullets(slide, bullets, Inches(0.85), Inches(2.85), Inches(4.55), Inches(2.6), 17)
    add_screenshot(slide, "03_setup_mfa_qr.png", Inches(5.8), Inches(1.55), Inches(6.35), Inches(4.85))


def slide_checkpoint(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide, RGBColor(7, 17, 31))
    add_label(slide, "Core Authentication Step", Inches(0.7), Inches(0.55), Inches(3.4))
    add_textbox(slide, "TOTP Verification Checkpoint", Inches(0.7), Inches(0.95), Inches(5.9), Inches(1.05), 36, True, WHITE)
    bullets = [
        "6-digit code is generated from HMAC-SHA1.",
        "30-second time steps match standard authenticator behavior.",
        "+/-1 time window reduces failures caused by small clock drift.",
        "Recovery code fallback is available but hidden until needed.",
    ]
    add_bullets(slide, bullets, Inches(0.85), Inches(2.5), Inches(4.9), Inches(3.4), 16)
    add_screenshot(slide, "07_totp_checkpoint.png", Inches(6.2), Inches(1.15), Inches(6.5), Inches(4.9))


def slide_recovery(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_title(slide, "Recovery Codes", "Backup codes help users recover access if the authenticator app is unavailable.")
    bullets = [
        "Eight recovery codes are generated after MFA setup.",
        "Each recovery code can only be used once.",
        "Only SHA-256 hashes of recovery codes are stored.",
        "The UI includes copy buttons for a complete user workflow.",
    ]
    add_bullets(slide, bullets, Inches(0.85), Inches(2.75), Inches(4.7), Inches(3.1), 16)
    add_screenshot(slide, "04_recovery_codes.png", Inches(5.9), Inches(1.5), Inches(6.25), Inches(4.9))


def slide_lockout_audit(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide, WHITE)
    add_title(slide, "Security Controls: Lockout and Audit Log", "The project includes defensive behavior beyond basic login.")
    bullets = [
        "Repeated password failures trigger a temporary lockout.",
        "Successful and failed password checks are recorded.",
        "TOTP failures, TOTP success, and recovery-code usage are recorded.",
        "The log creates evidence for security analysis and demonstrations.",
    ]
    add_bullets(slide, bullets, Inches(0.8), Inches(2.7), Inches(4.65), Inches(3.2), 16)
    add_screenshot(slide, "06_login_lockout.png", Inches(5.8), Inches(1.45), Inches(3.6), Inches(2.8))
    add_screenshot(slide, "09_security_log.png", Inches(8.45), Inches(3.1), Inches(3.9), Inches(3.0))


def slide_dashboard(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide)
    add_title(slide, "Expected Results and Demo Output", "The final system can demonstrate success, failure, recovery, and monitoring.")
    bullets = [
        "Working registration and email login.",
        "Google Authenticator compatible MFA setup.",
        "Password failure lockout and visible security events.",
        "Authenticated dashboard with MFA status and recovery-code count.",
    ]
    add_bullets(slide, bullets, Inches(0.85), Inches(2.75), Inches(4.6), Inches(3.2), 16)
    add_screenshot(slide, "08_dashboard_security_overview.png", Inches(5.85), Inches(1.45), Inches(6.3), Inches(5.0))


def slide_timeline(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide, WHITE)
    add_title(slide, "Timeline and Conclusion", "The project is realistic, useful, and suitable for a final security demonstration.")
    timeline = [
        "Week 1: Research TOTP, threat model, and MFA requirements.",
        "Week 2: Build email registration and password login.",
        "Week 3: Implement QR enrollment and TOTP verification.",
        "Week 4: Add recovery codes, lockout, and audit logs.",
        "Week 5: Test full workflows, prepare report, and final demo.",
    ]
    add_bullets(slide, timeline, Inches(0.9), Inches(2.65), Inches(6.1), Inches(3.4), 16)
    add_card(slide, Inches(7.45), Inches(2.35), Inches(4.2), Inches(2.8), RGBColor(239, 246, 255))
    add_textbox(slide, "Conclusion", Inches(7.8), Inches(2.72), Inches(3.3), Inches(0.45), 24, True)
    add_textbox(slide, "The system improves account security beyond passwords and demonstrates practical authentication engineering with clear security logic.", Inches(7.8), Inches(3.3), Inches(3.25), Inches(1.25), 15, False, MUTED)


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    for fn in [
        slide_title,
        slide_menu,
        slide_problem,
        slide_objectives,
        slide_architecture,
        slide_registration,
        slide_enrollment,
        slide_checkpoint,
        slide_recovery,
        slide_lockout_audit,
        slide_dashboard,
        slide_timeline,
    ]:
        fn(prs)
    prs.save(OUT)

    guide = """# Proposal PPT Screenshot Guide

| Slide | Topic | Screenshot Used |
|---|---|---|
| 1 | Title | `01_home.png` |
| 2 | Menu | `08_dashboard_security_overview.png` |
| 3 | Background and Problem | `05_email_login.png` |
| 4 | Objectives | `02_register.png` |
| 5 | Architecture | Native PowerPoint system diagram |
| 6 | Registration and Email Identity | `02_register.png` |
| 7 | MFA Enrollment | `03_setup_mfa_qr.png` |
| 8 | TOTP Checkpoint | `07_totp_checkpoint.png` |
| 9 | Recovery Codes | `04_recovery_codes.png` |
| 10 | Lockout and Audit Log | `06_login_lockout.png`, `09_security_log.png` |
| 11 | Expected Results | `08_dashboard_security_overview.png` |
| 12 | Timeline and Conclusion | Native PowerPoint summary card |
"""
    GUIDE.write_text(guide, encoding="utf-8")
    print(OUT)
    print(GUIDE)


if __name__ == "__main__":
    build()
