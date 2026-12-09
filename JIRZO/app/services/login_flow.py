import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import current_app, request

from app import db
from app.models import LoginEvent
from app.risk_engine.engine import evaluate_login
from app.services.request_info import client_ip

try:
    from user_agents import parse as parse_user_agent   # pip install user-agents
except ImportError:
    parse_user_agent = None

log = logging.getLogger(__name__)


def _local_hour() -> int:
    """The hour used for the 'unusual hour' signal, in the app's configured time zone."""
    name = current_app.config.get("APP_TIMEZONE", "UTC")
    try:
        return datetime.now(ZoneInfo(name)).hour
    except ZoneInfoNotFoundError:
        # On Windows this means: pip install tzdata. Fall back to UTC so the event is still recorded.
        log.warning("time zone %r not found, using UTC", name)
        return datetime.now(timezone.utc).hour


def _device_fields() -> dict:
    """Raw user agent for investigations, plus browser and OS families (no version numbers)."""
    ua_string = (request.user_agent.string or "")[:255]
    fields = {"device_info": ua_string, "browser_info": None, "os_info": None}
    if parse_user_agent and ua_string:
        ua = parse_user_agent(ua_string)
        fields["browser_info"] = (ua.browser.family or "")[:255] or None
        fields["os_info"] = (ua.os.family or "")[:255] or None
    return fields


def _known_countries(user_id) -> list:
    rows = (db.session.query(LoginEvent.country)
            .filter(LoginEvent.u_id == user_id,
                    LoginEvent.success.is_(True),
                    LoginEvent.country.isnot(None))
            .distinct())
    return [c for (c,) in rows]


def risk_mode() -> str:
    """'off' = do nothing, 'shadow' = score and record only (default), 'enforce' = routes act on the result."""
    mode = str(current_app.config.get("RISK_MODE", "shadow")).lower()
    return mode if mode in ("off", "shadow", "enforce") else "shadow"


def action_to_apply(result) -> str:
    """
    What a route should act on. Outside enforce mode, or if scoring failed, this is always
    'allow', meaning the route behaves exactly as it did before the engine existed.
    (A failed risk check fails OPEN, so an engine problem can never lock people out.)
    """
    if result is None or risk_mode() != "enforce":
        return "allow"
    return result["policy_action"]


def record_login_event(user, method, *, success, known_device, trusted_device_id=None):
    """
    Score a login with the risk engine and save it as a LoginEvent.

    Rules for the caller:
      * Call it AFTER the route's own db.session.commit(). A failure here rolls the
        session back, which would also discard changes the route has not committed yet.
      * Failed password: call it after password_attempt is incremented and committed,
        so the stored count includes this failure.
      * Correct password: call it BEFORE password_attempt is reset to 0, so the event
        keeps the count of failures that led up to this login.
      * Pass method="password" or "google". `success` means the credentials were accepted.

    Never raises. Returns the engine result, or None if the mode is 'off' or scoring or
    saving failed. Routes should not read the result directly: use action_to_apply(result),
    which is 'allow' in shadow mode, so shadow mode cannot change what a user sees.
    """
    mode = risk_mode()
    if mode == "off":
        return None
    enforced = mode == "enforce"

    # 1. Score (no database writes, so a failure here leaves the session untouched)
    try:
        result = evaluate_login(
            login_method=method,
            known_device=known_device,
            password_attempts=user.password_attempt or 0,
            otp_requests=user.otp_resend_count or 0,
            two_factor_enabled=user.two_factor_enabled,
            login_hour=_local_hour(),
            country=None,                       # set once the IP lookup exists
            known_countries=_known_countries(user.user_id),
        )
    except Exception:
        log.exception("risk evaluation failed")
        return None

    # 2. Save the event
    try:
        db.session.add(LoginEvent(
            u_id=user.user_id,
            login_method=method,
            success=success,
            ip_address=client_ip() or "unknown",
            trusted_device_id=trusted_device_id,
            features={**result["features"],
                      "model_score": result["model_score"],
                      "rule_score": result["rule_score"]},
            risk_score=result["rule_score"],
            decision=result["decision"],
            floor_reasons=result["floor_reasons"],
            policy_action=result["policy_action"],
            enforced=enforced,
            **_device_fields(),
        ))
        db.session.commit()
        return result
    except Exception:
        db.session.rollback()
        log.exception("saving login event failed")
        return None