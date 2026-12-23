import datetime
from app import db
from flask import current_app, has_request_context, session
from app.services.request_info import client_ip
from app.models import AuditLog
from datetime import datetime, timezone
from sqlalchemy.orm import Session

ip_address=client_ip()

def audit_log_action(action, entity, user_id=None, username=None):
    now = datetime.now(timezone.utc)
    if has_request_context():
        if username is None:
            username = session.get("username")
        if user_id is None:
            user_id = session.get("user_id")
    try:
        with Session(db.engine) as log_session:
            log_session.add(AuditLog(
                date=now.date(),
                time=now.time(),
                username=(username or "unknown")[:50],
                ip_address=client_ip(),
                action=action,
                entity=entity,
                u_id=user_id,
            ))
            log_session.commit()
    except Exception:
        current_app.logger.exception("audit log write failed (%s)", action)