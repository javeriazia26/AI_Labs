
from email.mime import message
import os
import smtplib
from email.message import EmailMessage
from flask import current_app

def _app_name():
    # Optional: add APP_NAME to config.py to change the name used in emails.
    return current_app.config.get("APP_NAME", "Jirzo")


def _send(email, subject, body, success_msg, fail_msg):
    cfg = current_app.config
    try:
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = cfg["MAIL_USERNAME"]
        message["To"] = email
        message.set_content(body)

        if os.getenv("MAIL_MODE") == "console":
            print(f"\n--- EMAIL (not sent) ---\nTo: {email}\nSubject: {subject}\n\n{body}\n------------------------\n")
            return success_msg, "success"
        
        port = int(cfg["MAIL_PORT"])

        if port == 465:
            smtp_cm = smtplib.SMTP_SSL(cfg["MAIL_SERVER"], port, timeout=30)
        else:
            smtp_cm = smtplib.SMTP(cfg["MAIL_SERVER"], port, timeout=30)

        with smtp_cm as smtp:
            if port != 465:
                smtp.starttls()
            smtp.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
            smtp.send_message(message)
            
    except Exception:
        current_app.logger.exception("Email send failed (subject: %s)", subject)
        return fail_msg, "error"


# =========================================================
# OTP emails (the code is in the body, so never log the body)
# =========================================================

def send_verification_email(email, otp):
    body = f"""Hi, {email}
We received your request to verify your email to use {_app_name()}.
Your verification code is: {otp}

This code will expire in 5 minutes.

If you didn't create this account, please ignore this email.
"""
    return _send(email, "Verify Your Email", body,
                 "Verification email sent successfully.",
                 "Unable to send verification email. Please try again later.")


def send_reset_password_email(email, otp):
    body = f"""Hi, {email}
We received a request to reset your {_app_name()} password.
Your verification code is: {otp}

This code will expire in 5 minutes.

If you didn't request a password reset, you can ignore this email.
Never share this code with anyone.
"""
    return _send(email, "Reset Your Password", body,
                 "Reset password email sent successfully.",
                 "Unable to send reset password email. Please try again later.")


def send_device_verification_email(email, otp):
    body = f"""Hi, {email}
We noticed a login attempt to your {_app_name()} account from a device we don't recognize.
To make sure it's really you, enter this verification code:

Your verification code is: {otp}

This code will expire in 5 minutes.

If this wasn't you, don't share the code and secure your account right away
(review your account activity and change your password if you have one).
"""
    return _send(email, "Verify Your Device", body,
                 "Verification device email sent successfully.",
                 "Unable to send verification device email. Please try again later.")


# =========================================================
# Security alert (no code inside)
# =========================================================

def send_alert_email(email, subject="Alert: Unauthorized Login Attempt", body=None):
    """
    Called as send_alert_email(email) it sends the default alert.
    Pass subject and body to describe a specific event (what happened, when,
    roughly where, which device) so the user can tell a real alert from noise.
    """
    if body is None:
        body = f"""Hi, {email}
We noticed an unauthorized login attempt to your {_app_name()} account.
If this was not you, we recommend securing your account immediately
and reviewing your account activity.
"""
    return _send(email, subject, body,
                 "Alert email sent successfully.",
                 "Unable to send alert email. Please try again later.")
    
    
    
def send_device_confirm_email(email, url, *, username=None, device_name=None, ip=None,
                              when=None, reset_url=None, valid_days=7):
    details = []
    if device_name:
        details.append(f"  Device: {device_name}")
    if ip:
        details.append(f"  IP address: {ip}")
    if when:
        details.append(f"  Time: {when:%d %b %Y, %H:%M} UTC")
    details_block = "\n".join(details) + "\n\n" if details else ""

    if reset_url:
        secure = f"If this wasn't you, change your password right away:\n{reset_url}"
    else:
        secure = "If this wasn't you, change your password right away."

    body = f"""Hi {username or email},

Someone just signed in to your {_app_name()} account from a device we don't recognize.

{details_block}Please review this sign-in. The link below opens a page where you can choose
"Yes, it was me" or "No, it wasn't me":

{url}

The link can be used once and expires in {valid_days} days. Opening it does not confirm
anything by itself.

{secure}
"""
    return _send(email, "Review a new sign-in to your account", body,
                 "Device confirmation email sent successfully.",
                 "Unable to send device confirmation email. Please try again later.")