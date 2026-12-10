import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import current_app, request

from app import db
from app.models import LoginEvent
from app.risk_engine.engine import evaluate_login
from app.services.geo_service import lookup_ip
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

def _local_now() -> datetime:
    """Current time in the app's time zone (APP_TIMEZONE), saved without tzinfo."""
    name = current_app.config.get("APP_TIMEZONE", "UTC")
    try:
        return datetime.now(ZoneInfo(name)).replace(tzinfo=None)
    except ZoneInfoNotFoundError:
        return datetime.now(timezone.utc).replace(tzinfo=None)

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
    """Given the result of evaluate_login, return the action to apply to this login attempt."""
    if result is None or risk_mode() != "enforce":
        return "allow"
    return result["policy_action"]


def record_login_event(user, method, *, success, known_device, trusted_device_id=None):

    
    ip = current_app.config.get("TEST_IP") or client_ip()
    country, latitude, longitude = lookup_ip(ip)

    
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
            country=country,
            known_countries=_known_countries(user.user_id),
        )
    except Exception:
        log.exception("risk evaluation failed")
        return None

    # 2. Save the event
    try:
        db.session.add(LoginEvent(
            u_id=user.user_id,
            created_at=_local_now(),
            login_method=method,
            success=success,
            ip_address=ip or "unknown",
            trusted_device_id=trusted_device_id,
            features={**result["features"],
                      "model_score": result["model_score"],
                      "rule_score": result["rule_score"]},
            risk_score=result["rule_score"],
            decision=result["decision"],
            floor_reasons=result["floor_reasons"],
            policy_action=result["policy_action"],
            enforced=enforced,
            country=country,
            latitude=latitude,
            longitude=longitude,
            **_device_fields(),
        ))
        db.session.commit()
        return result
    except Exception:
        db.session.rollback()
        log.exception("saving login event failed")
        return None