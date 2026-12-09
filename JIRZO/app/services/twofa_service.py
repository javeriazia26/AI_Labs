import base64
import io

import qrcode

from app import db
from app.services.authenticator_service import (
    decrypt_secret,
    encrypt_secret,
    generate_provisioning_uri,
    generate_secret,
    verify_code,
)


def start_2fa_setup(user, issuer_name="Jirzo"):
    """Create a new TOTP secret and QR code. Returns (secret, qr_code_base64)."""
    secret = generate_secret()
    uri = generate_provisioning_uri(secret, user.email_id, issuer_name=issuer_name)

    qr = qrcode.make(uri)
    buffer = io.BytesIO()
    qr.save(buffer, format="PNG")
    qr_code = base64.b64encode(buffer.getvalue()).decode()

    return secret, qr_code


def confirm_2fa_setup(user, secret, code):
    """Verify the code against the temp secret, then enable 2FA. Returns (ok, message)."""
    if not secret:
        return False, "2FA setup has not been started. Please try again."

    if not code:
        return False, "Please enter the authenticator code."

    if not verify_code(secret, code):
        return False, "Invalid authenticator code."

    user.totp_secret = encrypt_secret(secret)
    user.two_factor_enabled = True

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return False, "Something went wrong while enabling 2FA."

    return True, "Two-factor authentication enabled successfully."


def disable_2fa_for_user(user, code):
    """Verify the code, then disable 2FA. Returns (ok, message)."""
    if not user.two_factor_enabled:
        return False, "Two-factor authentication is already disabled."

    if not code:
        return False, "Please enter your authenticator code."

    if not user.totp_secret:
        return False, "Two-factor authentication data was not found."

    secret = decrypt_secret(user.totp_secret)

    if not verify_code(secret, code):
        return False, "Invalid authenticator code."

    user.two_factor_enabled = False
    user.totp_secret = None

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return False, "Something went wrong while disabling 2FA."

    return True, "Two-factor authentication has been disabled."