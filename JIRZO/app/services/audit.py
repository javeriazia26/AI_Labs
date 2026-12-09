import datetime
from app import db
from flask import current_app, has_request_context, session
from app.services.request_info import client_ip
from app.models import AuditLog

from datetime import datetime

ip_address=client_ip()

def audit_log_action(action, entity, user_id=None, username=None):
    """
    Write one audit row. An audit failure is logged but never breaks the request.
    Same call as before: audit_log_action("login", "credential", user_id=..., username=...)
    """
    now = datetime.now()  # local time, same as the old function (switch to UTC later if you want)
    if has_request_context():
        if username is None:
            username = session.get("username")
        if user_id is None:
            user_id = session.get("user_id")
    try:
        db.session.add(AuditLog(
            date=now.date(),
            time=now.time(),
            username=(username or "unknown")[:50],
            ip_address=client_ip(),
            action=action,
            entity=entity,
            u_id=user_id,
        ))
        db.session.commit()
    except Exception:
        db.session.rollback()
        current_app.logger.exception("audit log write failed (%s)", action)

