import logging
import secrets
from datetime import datetime, timedelta

from flask import request, url_for

from app import db
from app.models import PendingDevice, TrustedDevice
from app.services.audit import audit_log_action
from app.services.email_service import send_device_confirm_email
from app.services.encryption_service import hash_data

log = logging.getLogger(__name__)
PENDING_DAYS = 7

try:
    from user_agents import parse as parse_ua
except ImportError:
    parse_ua = None


def device_label() -> str:
    ua = request.user_agent.string or ""
    if parse_ua and ua:
        p = parse_ua(ua)
        return f"{p.browser.family} on {p.os.family}"[:100]
    return "Unknown Device"


def _cleanup():
    """Delete requests that expired, so unsent or ignored ones do not pile up."""
    PendingDevice.query.filter(PendingDevice.expires_at < datetime.utcnow()).delete(synchronize_session=False)


def start_device_confirmation(user, ip):
    """Create the cookie token and a pending record. Returns (device_token, confirm_token)."""
    _cleanup()
    device_token, confirm_token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    db.session.add(PendingDevice(
        u_id=user.user_id,
        device_token_hash=hash_data(device_token),
        confirm_token_hash=hash_data(confirm_token),
        device_name=device_label(),
        ip_address=ip,
        expires_at=datetime.utcnow() + timedelta(days=PENDING_DAYS),
    ))
    db.session.commit()
    return device_token, confirm_token


def open_pending(user, device_token):
    """The unexpired pending request that belongs to this browser's cookie, if any."""
    if not device_token:
        return None
    return PendingDevice.query.filter(
        PendingDevice.u_id == user.user_id,
        PendingDevice.device_token_hash == hash_data(device_token),
        PendingDevice.status == "pending",
        PendingDevice.expires_at > datetime.utcnow(),
    ).first()


def has_open_request(user, device_token) -> bool:
    return open_pending(user, device_token) is not None


def find_open_pending(confirm_token):
    p = PendingDevice.query.filter_by(confirm_token_hash=hash_data(confirm_token)).first()
    if p is None or p.status != "pending" or p.expires_at < datetime.utcnow():
        return None
    return p


def confirm_pending(p):
    db.session.add(TrustedDevice(u_id=p.u_id, device_token_hash=p.device_token_hash,
                                 device_name=p.device_name, created_at=datetime.utcnow()))
    p.status = "confirmed"
    db.session.commit()


def deny_pending(p):
    p.status = "denied"
    db.session.commit()


def _send(user, pending, confirm_token, ip) -> bool:
    """Email the review link. True only if the mail function reports success. Never raises."""
    try:
        result = send_device_confirm_email(
            user.email_id,
            url_for("auth.confirm_device", token=confirm_token, _external=True),
            username=user.username, device_name=pending.device_name, ip=ip,
            when=datetime.utcnow(), reset_url=url_for("auth.forgot_password", _external=True),
            valid_days=PENDING_DAYS,
        )
        return bool(result) and result[1] == "success"      # adjust if _send uses another success category
    except Exception:
        log.exception("device confirmation email failed")
        return False


def announce_new_device(user, device_token, confirm_token, ip) -> bool:
    """Email the owner and always leave an in-app notification, even if the email fails."""
    from app.routes.user.notification import create_notification      # imported here to avoid a circular import

    pending = open_pending(user, device_token)
    sent = _send(user, pending, confirm_token, ip) if pending else False
    audit_log_action("sent-device-confirmation" if sent else "device-confirmation-email-failed",
                     "email", user_id=user.user_id, username=user.username)
    note = ("A new device signed in to your account. We emailed you a link to review it." if sent else
            "A new device signed in to your account. We could not send the review email; "
            "open your dashboard on that device to send it again.")
    create_notification(user_id=user.user_id, title="New device signed in", message=note,
                        notification_type="security")
    return sent


def resend_confirmation(user, device_token, ip) -> bool:
    """Send a fresh link for this browser's open request. Only the hash of the old link is stored,
    so a new one is made. Returns True if the email went out."""
    pending = open_pending(user, device_token)
    if pending is None:
        return False
    confirm_token = secrets.token_urlsafe(32)
    pending.confirm_token_hash = hash_data(confirm_token)
    db.session.commit()
    return _send(user, pending, confirm_token, ip)