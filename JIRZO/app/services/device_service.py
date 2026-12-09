import secrets
from datetime import datetime, timedelta

from flask import request

from app import db
from app.models import PendingDevice, TrustedDevice
from app.services.encryption_service import hash_data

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


def start_device_confirmation(user, ip):
    """Create the cookie token and a pending record. Returns (device_token, confirm_token)."""
    device_token = secrets.token_urlsafe(32)
    confirm_token = secrets.token_urlsafe(32)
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


def has_open_request(user, device_token):
    if not device_token:
        return False
    return PendingDevice.query.filter(
        PendingDevice.u_id == user.user_id,
        PendingDevice.device_token_hash == hash_data(device_token),
        PendingDevice.status == "pending",
        PendingDevice.expires_at > datetime.utcnow(),
    ).first() is not None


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