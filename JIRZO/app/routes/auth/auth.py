# Authorization Routes
from datetime import datetime, timedelta

from flask import Blueprint, render_template, redirect, request, url_for, flash, session
from app import db
from app.models import User, TrustedDevice
from app.routes.auth.set_pass import EmailForm
from app.routes.auth.reg_form import RegistrationForm
from app.routes.auth.login_form import loginForm
from app.services.audit import audit_log_action
from werkzeug.security import check_password_hash, generate_password_hash

from app.routes.user.notification import create_notification
from app.services.device_service import confirm_pending, deny_pending, device_label, find_open_pending, has_open_request, start_device_confirmation
from app.services.email_service import send_alert_email, send_device_confirm_email
from app.services.encryption_service import hash_data
from app.services.otp_service import send_resend_otp
from app.services.login_flow import record_login_event


from datetime import datetime
from flask import current_app, request
from app import db
from app.services.request_info import client_ip

auth_bp = Blueprint('auth', __name__)


def _find_trusted_device(user):
    cookie_name = f"device_token_{user.user_id}"
    device_token = request.cookies.get(cookie_name)
    trusted = None
    if device_token:
        trusted = TrustedDevice.query.filter_by(
            u_id=user.user_id,
            device_token_hash=hash_data(device_token),
        ).first()
    return cookie_name, device_token, trusted


def _complete_login(user, cookie_name, device_token):
    session['user_id'] = user.user_id
    session['username'] = user.username
    audit_log_action("login", "credential", user_id=user.user_id, username=user.username)
    

    
    flash("Login Successful!", "success")
    response = redirect(url_for("dash.user_dash"))
    
    
    if device_token:
        response.set_cookie(cookie_name, device_token, httponly=True,
                            secure=request.is_secure, samesite="Lax",
                            max_age=60 * 60 * 24 * 30)
    return response


@auth_bp.route("/confirm-device/<token>", methods=["GET", "POST"])
def confirm_device(token):
    pending = find_open_pending(token)
    if pending is None:
        return render_template("auth/confirm_device.html", state="invalid")

    user = db.session.get(User, pending.u_id)
    if request.method == "POST":
        choice = request.form.get("choice")
        if choice == "confirm":
            confirm_pending(pending)
            audit_log_action("device-confirmed", "credential", user_id=user.user_id, username=user.username)
            create_notification(user_id=user.user_id, title="Device confirmed",
                                message=f"{pending.device_name} is now a trusted device.",
                                notification_type="security")
            return render_template("auth/confirm_device.html", state="confirmed")
        if choice == "deny":
            deny_pending(pending)
            audit_log_action("device-denied", "credential", user_id=user.user_id, username=user.username)
            create_notification(user_id=user.user_id, title="Sign-in reported as not you",
                                message="You reported a new-device sign-in. Please change your password.",
                                notification_type="security")
            return render_template("auth/confirm_device.html", state="denied")

    return render_template("auth/confirm_device.html", state="ask", device=pending.device_name,
                           when=pending.created_at)
    
@auth_bp.route('/')
def index():
    return render_template('auth/index.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    form = RegistrationForm()
    if form.validate_on_submit():
        username = form.username.data
        email = form.email.data
        password = form.password.data

        hashed_password = generate_password_hash(password)

        #check user exists or not
        existing_user = User.query.filter(
            (User.username == username) | (User.email_id == email)
        ).first()
        if existing_user:
            flash("User already Exists", "info")
            return redirect(url_for('auth.register'))

        #add user if not not exists
        user = User(
            username=username,
            full_name=username,
            email_id=email,
            pass_hash=hashed_password,
        )

        db.session.add(user)
        db.session.commit()
        
        session['pending_user_id'] = user.user_id

        message, category = send_resend_otp(user.user_id, purpose="email-verification")
        audit_log_action("register", "credential", user_id=user.user_id, username=username)
        audit_log_action("sent-email-verification", "email-otp", user_id=user.user_id, username=username)
        create_notification(
            user_id=user.user_id,
            title="Welcome to Jirzo!",
            message="Your account has been created successfully.",
            notification_type="security"
        )

        if category == "warning":
            flash(message, category)


        flash("Registered Successfully", "success")
        return redirect(url_for('verify.verify'))

    return render_template('auth/register.html', form=form)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    form = loginForm()
    now = datetime.utcnow()

    if not form.validate_on_submit():
        return render_template("auth/login.html", form=form)

    user = User.query.filter_by(email_id=form.email.data).first()
    password = form.password.data

    if user is None:
        flash("Invalid username or password", "error")
        return render_template("auth/login.html", form=form)

    # 1. locked? check before touching the password
    if user.account_lock_until:
        if now < user.account_lock_until:
            flash("Your account is temporarily locked. Please try again later.", "error")
            return render_template("auth/login.html", form=form)
        user.account_lock_until = None      # lock expired
        user.password_attempt = 0
        db.session.commit()

    # 2. Google-only account: no password to check, and don't count it as a failure
    if not user.pass_hash:
        flash("Invalid username or password", "error")
        return render_template("auth/login.html", form=form)

    cookie_name, device_token, trusted_device = _find_trusted_device(user)
    known_device = trusted_device is not None
    trusted_id = trusted_device.device_id if trusted_device else None

    # 3. wrong password
    if not check_password_hash(user.pass_hash, password):
        user.password_attempt += 1
        locked_now = user.password_attempt >= 5
        if locked_now:
            user.account_lock_until = now + timedelta(days=1)
        db.session.commit()

        # shadow mode: record only, after the counter is committed
        record_login_event(user, "password", success=False,
                           known_device=known_device, trusted_device_id=trusted_id)

        audit_log_action("login_failed", "credential", user_id=user.user_id, username=user.username)
        create_notification(user_id=user.user_id, title="Login Failed",
                            message="Your login attempt has failed.",
                            notification_type="security")
        if locked_now:
            audit_log_action("account_locked", "credential", user_id=user.user_id, username=user.username)
            create_notification(user_id=user.user_id, title="Account Temporarily Locked",
                                message="Your account has been locked after multiple failed login attempts.",
                                notification_type="security")

        flash("Invalid username or password", "error")
        return render_template("auth/login.html", form=form)

    # 4. correct password, email not verified yet
    if not user.verified:
        session['pending_user_id'] = user.user_id
        message, category = send_resend_otp(user.user_id, purpose="email-verification")
        audit_log_action("sent-email-verification", "email-otp",
                         user_id=user.user_id, username=user.username)
        flash(message, category)
        return redirect(url_for('verify.verify'))

    # 5. correct password: record the event BEFORE clearing the counter
    record_login_event(user, "password", success=True,
                       known_device=known_device, trusted_device_id=trusted_id)
    user.password_attempt = 0
    db.session.commit()

    # 6. known device: straight in, with or without 2FA
    if trusted_device:
        trusted_device.last_used_at = now
        db.session.commit()

        return _complete_login(user, cookie_name, device_token)

    # 7. unknown device + 2FA: device verification
    if user.two_factor_enabled:
        session['pending_user_id'] = user.user_id
        send_alert_email(user.email_id)
        audit_log_action("unauthorized-device-login", "credential", user_id=user.user_id, username=user.username)
        audit_log_action("sent-alert-email", "email", user_id=user.user_id, username=user.username)
        record_login_event(user, "unauthorized-device", success=False,
                       known_device=False, trusted_device_id=None)
        create_notification(user_id=user.user_id, title="Unauthorized Device Login",
                            message="An unauthorized device attempted to log in to your account.",
                            notification_type="security")

        send_resend_otp(user.user_id, purpose="device-verification")
        audit_log_action("device-verification-email", "email-otp", user_id=user.user_id, username=user.username)
        create_notification(user_id=user.user_id, title="Device Verification Email Sent",
                            message="We sent a device verification email. Please check your inbox and spam folder.",
                            notification_type="security")
        return redirect(url_for('verify.verify_device'))


    # 8. unknown device, no 2FA: let in, and ask the owner to confirm this browser by email
    if has_open_request(user, device_token):
        return _complete_login(user, cookie_name, device_token)      # already asked, no new email

    new_token, confirm_token = start_device_confirmation(user, client_ip() or "unknown")
    send_device_confirm_email(
        user.email_id,
        url_for("auth.confirm_device", token=confirm_token, _external=True),
        username=user.username,
        device_name=device_label(),
        ip=client_ip() or "unknown",
        when=datetime.utcnow(),
        reset_url=url_for("auth.forgot_password", _external=True),
    )
    record_login_event(user, "unauthorized-device", success=True,
            known_device=False, trusted_device_id=None)
    audit_log_action("unauthorized-device-login", "credential", user_id=user.user_id, username=user.username)
    audit_log_action("sent-device-confirmation", "email", user_id=user.user_id, username=user.username)
    create_notification(user_id=user.user_id, title="New device signed in",
                        message="A new device logged in to your account. Check your email to confirm it.",
                        notification_type="security")
    return _complete_login(user, cookie_name, new_token)             # sets the cookie that the pending record holds

@auth_bp.route('/logout')
def logout():
    user_id = session.get('user_id')
    username = session.get('username')

    session.clear()

    audit_log_action("logout", "credential", user_id=user_id, username=username)
    flash("You have been logged out.", "error")
    response = redirect(url_for('auth.login'))
    response.delete_cookie('session', path='/')   # force the browser to drop it
    return response


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    form = EmailForm()
    
    if form.validate_on_submit():
        submitted_email = form.email.data
        user = User.query.filter_by(email_id=submitted_email).first()

        if user:
            session["reset_user_id"] = user.user_id
            message, category = send_resend_otp(user.user_id, purpose="password-reset")
            audit_log_action("forgot_password", "otp_requested",
                             user_id=user.user_id, username=user.username)
            create_notification(user_id=user.user_id, title="Password Reset Requested",
                                message="A password reset request has been initiated for this email address.",
                                notification_type="security")

        flash("If that email is registered, we've sent a reset code.", "info")
        return redirect(url_for("verify.verify_reset_otp"))

    return render_template("auth/forgot_pass.html", form=form)