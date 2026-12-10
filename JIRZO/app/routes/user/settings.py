from datetime import datetime

from werkzeug.security import generate_password_hash

from flask import (Blueprint, render_template, redirect, url_for, flash, session, request)

from app.services.audit import audit_log_action
from app.routes.user.notification import create_notification

from app.routes.auth.set_pass import SetPasswordForm
from app.services.twofa_service import (start_2fa_setup,confirm_2fa_setup,disable_2fa_for_user,)



from app import db
from app.models import User
from app.routes.user.user import user_required



settings_bp = Blueprint('settings', __name__)


# =========================================================
# SETTINGS PAGE
# =========================================================

@settings_bp.route('/settings')
def settings():
    denied = user_required()

    if denied:
        return denied

    user = User.query.get(session["user_id"])

    if not user:
        flash("User not found.", "error")
        return redirect(url_for("profile.profile"))

    active_tab = request.args.get("tab", "personal")

    return render_template(
        "user/settings.html",
        user=user,
        active_tab=active_tab
    )

# =========================================================
# SET PASSWORD
# =========================================================
@settings_bp.route('/settings/set-password', methods=['GET', 'POST'])
def set_password():
    denied = user_required()

    if denied:
        return denied

    user = User.query.get(session["user_id"])

    if not user:
        flash("User account not found.", "error")
        return redirect(url_for("settings.settings"))

    form = SetPasswordForm()

    if form.validate_on_submit():

        password = form.password.data
        confirm_password = form.confirm_password.data

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("user/set_password.html", form=form)

        if user.pass_hash:
            flash("You already have a password.", "info")
            return redirect(url_for("settings.settings"))

        user.pass_hash = generate_password_hash(password)

        db.session.commit()

        audit_log_action(
            "set-password",
            "credential",
            user_id=user.user_id,
            username=user.username
        )

        create_notification(
            user_id=user.user_id,
            title="Password Set Successfully",
            message="A password has been added to your Jirzo account.",
            notification_type="security"
        )

        flash("New password has been set successfully.", "success")
        return redirect(url_for("settings.settings"))

    return render_template("user/set_password.html", form=form)


# =========================================================
# CHANGE PASSWORD
# =========================================================

@settings_bp.route('/settings/password', methods=['POST'])
def change_password():
    denied = user_required()

    if denied:
        return denied
    
    return redirect(url_for('verify.reset_password'))
    
  # =========================================================
# ENABLE 2FA
# =========================================================

@settings_bp.route('/settings/2fa')
def enable_2fa():
    denied = user_required()
    if denied:
        return denied

    user = User.query.get(session["user_id"])
    if not user:
        flash("User not found.", "error")
        return redirect(url_for("settings.settings"))

    if user.two_factor_enabled:
        flash("Two-factor authentication is already enabled.", "info")
        return render_template("user/setup_2fa.html", user=user)

    secret, qr_code = start_2fa_setup(user)
    session["pending_2fa_secret"] = secret  # temporary, until verified

    return render_template(
        "user/setup_2fa.html",
        qr_code=qr_code,
        email=user.email_id,
        user=user
    )


# =========================================================
# VERIFY 2FA
# =========================================================

@settings_bp.route('/settings/2fa/verify', methods=['POST'])
def verify_2fa():
    denied = user_required()
    if denied:
        return denied

    user = User.query.get(session["user_id"])
    if not user:
        flash("User not found.", "error")
        return redirect(url_for("settings.settings"))

    code = request.form.get("code", "").strip()
    secret = session.get("pending_2fa_secret")

    ok, message = confirm_2fa_setup(user, secret, code)

    if not ok:
        flash(message, "error")
        return redirect(url_for("settings.enable_2fa"))

    session.pop("pending_2fa_secret", None)
    flash(message, "success")

    create_notification(
        user_id=user.user_id,
        title="Two-Factor Authentication Enabled",
        message="Two-factor authentication has been enabled for your account.",
        n_time=datetime.now().time(),
        notification_type="security"
    )

    return redirect(url_for("settings.settings"))


# =========================================================
# DISABLE 2FA
# =========================================================

@settings_bp.route('/settings/2fa/disable', methods=['POST'])
def disable_2fa():
    denied = user_required()
    if denied:
        return denied

    user = User.query.get(session["user_id"])
    if not user:
        flash("User not found.", "error")
        return redirect(url_for("settings.settings"))

    code = request.form.get("code", "").strip()

    ok, message = disable_2fa_for_user(user, code)

    if not ok:
        flash(message, "error")
        return redirect(url_for("settings.settings"))

    flash(message, "success")

    create_notification(
        user_id=user.user_id,
        title="Two-Factor Authentication Disabled",
        message="Two-factor authentication has been disabled for your account.",
        n_time=datetime.now().time(),
        notification_type="security"
    )

    return redirect(url_for("settings.settings"))




# =========================================================
# UPDATE NOTIFICATIONS
# =========================================================

@settings_bp.route('/settings/notifications', methods=['POST'])
def update_notifications():
    denied = user_required()

    if denied:
        return denied

    user = User.query.get(session["user_id"])

    if not user:
        flash("User not found.", "error")
        return redirect(url_for("settings.settings"))

    # Checkboxes only appear in form data when checked
    user.email_notifications = 'email_notifications' in request.form
    user.push_notifications = 'push_notifications' in request.form
    user.due_date_reminders = 'due_date_reminders' in request.form
    user.mentions_comments = 'mentions_comments' in request.form
    user.team_updates = 'team_updates' in request.form
    user.weekly_summary = 'weekly_summary' in request.form

    try:
        db.session.commit()
        flash("Notification preferences updated.", "success")
    except Exception:
        db.session.rollback()
        flash("Something went wrong while updating notifications.", "error")

    return redirect(url_for("settings.settings", tab="notifications"))