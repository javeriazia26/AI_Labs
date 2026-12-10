from datetime import datetime
import secrets
import traceback

from flask import Blueprint, redirect, url_for, session, flash, request

from app import db, oauth
from app.models import TrustedDevice, User, OAuthIdentity
from app.routes.user.notification import create_notification
from app.services.audit import audit_log_action
from app.services.device_service import (
    device_label, has_open_request, start_device_confirmation,
)
from app.services.email_service import send_alert_email, send_device_confirm_email
from app.services.encryption_service import hash_data
from app.services.login_flow import record_login_event
from app.services.otp_service import send_resend_otp
from app.services.request_info import client_ip

google_auth_bp = Blueprint("google_auth", __name__)

DEVICE_COOKIE_MAX_AGE = 60 * 60 * 24 * 30  # 30 days

from flask import current_app

def google_client():
    client = oauth.create_client("google")
    if client is None:
        oauth.register(
            name="google",
            client_id=current_app.config["GOOGLE_CLIENT_ID"],
            client_secret=current_app.config["GOOGLE_CLIENT_SECRET"],
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile"},
        )
        client = oauth.create_client("google")
    return client

def dashboard_redirect(user):
    return redirect(url_for("dash.user_dash"))


def start_session(user):
    session["user_id"] = user.user_id
    session["username"] = user.username


def set_device_cookie(response, user, token):
    response.set_cookie(
        f"device_token_{user.user_id}",
        token,
        httponly=True,
        secure=request.is_secure,      # True automatically on HTTPS
        samesite="Lax",
        max_age=DEVICE_COOKIE_MAX_AGE,
    )
    return response


def trust_this_device(user, response):

    token = secrets.token_urlsafe(32)
    db.session.add(TrustedDevice(
        u_id=user.user_id,
        device_token_hash=hash_data(token),
        device_name=device_label(),
        last_used_at=datetime.utcnow(),
    ))
    db.session.commit()
    return set_device_cookie(response, user, token)


def generate_google_username(email):
    base_username = email.split("@")[0].strip().lower()[:45]
    username = base_username
    counter = 1
    while User.query.filter_by(username=username).first():
        suffix = str(counter)
        username = f"{base_username[:50 - len(suffix)]}{suffix}"
        counter += 1
    return username


@google_auth_bp.route("/login/google")
def google_login():
    session["google_auth_action"] = "login"
    redirect_uri = url_for("google_auth.google_callback", _external=True)
    return google_client().authorize_redirect(redirect_uri)


@google_auth_bp.route("/register/google")
def google_register():
    session["google_auth_action"] = "register"
    redirect_uri = url_for("google_auth.google_callback", _external=True)
    return google_client().authorize_redirect(redirect_uri)


@google_auth_bp.route("/login/google/callback")
def google_callback():
    auth_action = session.pop("google_auth_action", "login")

    try:
        token = google_client().authorize_access_token()
        user_info = token.get("userinfo")

        if not user_info:
            flash("Unable to verify your Google account.", "error")
            return redirect(url_for("auth.login"))

        google_sub = user_info.get("sub")
        google_email = user_info.get("email")

        if not google_sub or not google_email or user_info.get("email_verified") is not True:
            flash("Google account verification failed.", "error")
            return redirect(url_for("auth.login"))

        normalized_email = google_email.strip().lower()

        identity = OAuthIdentity.query.filter_by(
            provider="google", provider_user_id=google_sub
        ).first()

        # ---------------------------------------------------------
        # REGISTER
        # ---------------------------------------------------------
        if auth_action == "register":
            if identity:
                flash("This Google account is already registered. Please log in.", "info")
                return redirect(url_for("auth.login"))

            if User.query.filter(db.func.lower(User.email_id) == normalized_email).first():
                flash("An account with this email already exists. Please use Google Login.", "info")
                return redirect(url_for("auth.login"))

            username = generate_google_username(normalized_email)
            full_name = user_info.get("name") or username

            new_user = User(
                username=username,
                full_name=full_name[:50],
                email_id=normalized_email,
                pass_hash=None,
                verified=True,                 # Google already verified this email
                picture=user_info.get("picture"),
            )
            db.session.add(new_user)
            db.session.flush()

            db.session.add(OAuthIdentity(
                user_id=new_user.user_id,
                provider="google",
                provider_user_id=google_sub,
                provider_email=normalized_email,
            ))
            db.session.commit()

            audit_log_action("google-registration", "oauth",
                             user_id=new_user.user_id, username=new_user.username)
            create_notification(
                user_id=new_user.user_id,
                title="Google Registration Successful",
                message="Your Jirzo account was created using Google.",
                notification_type="security",
            )

            # First login of the account, from a browser we are about to trust
            record_login_event(new_user, "google", success=True, known_device=True)

            start_session(new_user)
            flash("Account created successfully with Google!", "success")
            return trust_this_device(new_user, dashboard_redirect(new_user))

        # ---------------------------------------------------------
        # LOGIN: link by Google's verified email if there is no identity yet
        # ---------------------------------------------------------
        if not identity:
            existing_user = User.query.filter(
                db.func.lower(User.email_id) == normalized_email
            ).first()

            if not existing_user:
                flash("No Jirzo account found with this email. Please register first.", "error")
                return redirect(url_for("auth.login"))

            if OAuthIdentity.query.filter_by(user_id=existing_user.user_id, provider="google").first():
                flash("A different Google account is already linked to this Jirzo account.", "error")
                return redirect(url_for("auth.login"))

            # An account that never verified its email may have been pre-registered by someone
            # else who knows its password. Drop that password when Google takes the account over.
            if not existing_user.verified:
                existing_user.pass_hash = None
            existing_user.verified = True

            identity = OAuthIdentity(
                user_id=existing_user.user_id,
                provider="google",
                provider_user_id=google_sub,
                provider_email=normalized_email,
            )
            db.session.add(identity)
            db.session.commit()

            audit_log_action("google-account-linked", "oauth",
                             user_id=existing_user.user_id, username=existing_user.username)
            create_notification(
                user_id=existing_user.user_id,
                title="Google Account Linked",
                message="Your Google account was linked using Google's verified email.",
                notification_type="security",
            )

        user = db.session.get(User, identity.user_id)

        if not user:
            flash("Associated Jirzo account was not found.", "error")
            return redirect(url_for("auth.login"))

        if normalized_email != user.email_id.strip().lower():
            flash("Your Google email does not match your Jirzo account email.", "error")
            return redirect(url_for("auth.login"))

        # ---------------------------------------------------------
        # Account lock
        # ---------------------------------------------------------
        now = datetime.utcnow()

        if user.account_lock_until:
            if now < user.account_lock_until:
                flash("Your account is temporarily locked. Please try again later.", "error")
                return redirect(url_for("auth.login"))

            user.account_lock_until = None
            user.password_attempt = 0
            db.session.commit()

        # ---------------------------------------------------------
        # Which device is this?
        # ---------------------------------------------------------
        device_token = request.cookies.get(f"device_token_{user.user_id}")
        trusted_device = None
        if device_token:
            trusted_device = TrustedDevice.query.filter_by(
                u_id=user.user_id,
                device_token_hash=hash_data(device_token),
            ).first()

        # Shadow mode: score and record this login (the result is not used yet).
        # Google already verified the person, so there is no email-code step here.
        record_login_event(
            user, "google", success=True,
            known_device=trusted_device is not None,
            trusted_device_id=trusted_device.device_id if trusted_device else None,
        )

        # ---------------------------------------------------------
        # Known device -> in
        # ---------------------------------------------------------
        if trusted_device:
            trusted_device.last_used_at = now
            db.session.commit()

            start_session(user)
            audit_log_action("login", "credential", user_id=user.user_id, username=user.username)
            flash("Google Login Successful!", "success")
            return dashboard_redirect(user)

        # ---------------------------------------------------------
        # Unknown device + 2FA on -> device verification (code by email), as in the password login
        # ---------------------------------------------------------
        if user.two_factor_enabled:
            session["pending_user_id"] = user.user_id

            send_alert_email(user.email_id)
            audit_log_action("unauthorized-device-login", "credential",
                             user_id=user.user_id, username=user.username)
            create_notification(
                user_id=user.user_id,
                title="Unauthorized Device Login",
                message="A new device attempted to log in to your account.",
                notification_type="security",
            )

            send_resend_otp(user.user_id, purpose="device-verification")
            audit_log_action("device-verification-email", "email-otp",
                             user_id=user.user_id, username=user.username)
            create_notification(
                user_id=user.user_id,
                title="Device Verification Email Sent",
                message="A device verification code has been sent to your email.",
                notification_type="security",
            )
            return redirect(url_for("verify.verify_device"))

        # ---------------------------------------------------------
        # Unknown device + 2FA off -> let in, and ask the owner to confirm this browser by email
        # ---------------------------------------------------------
        start_session(user)
        audit_log_action("login", "credential", user_id=user.user_id, username=user.username)
        flash("Google Login Successful!", "success")

        if has_open_request(user, device_token):
            return dashboard_redirect(user)                  # already asked for this browser

        ip = client_ip() or "unknown"
        new_token, confirm_token = start_device_confirmation(user, ip)
        send_device_confirm_email(
            user.email_id,
            url_for("auth.confirm_device", token=confirm_token, _external=True),
            username=user.username,
            device_name=device_label(),
            ip=ip,
            when=now,
            reset_url=url_for("auth.forgot_password", _external=True),
        )
        audit_log_action("unauthorized-device-login", "credential",
                         user_id=user.user_id, username=user.username)
        audit_log_action("sent-device-confirmation", "email",
                         user_id=user.user_id, username=user.username)
        create_notification(
            user_id=user.user_id,
            title="New device signed in",
            message="A new device logged in to your account. Check your email to confirm it.",
            notification_type="security",
        )
        return set_device_cookie(dashboard_redirect(user), user, new_token)

    except Exception:
        db.session.rollback()
        print("GOOGLE LOGIN ERROR:")
        traceback.print_exc()
        flash("Google Sign-In failed. Please try again.", "error")
        return redirect(url_for("auth.login"))