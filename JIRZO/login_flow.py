import logging
from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import current_app, request

from app import db
from app.models import LoginEvent
from app.risk_engine.engine import evaluate_login
from app.services.geo_service import lookup_ip
from app.services.request_info import client_ip, client_location

try:
    from user_agents import parse as parse_user_agent   # pip install user-agents
except ImportError:
    parse_user_agent = None

log = logging.getLogger(__name__)

MIN_TRAVEL_KM = 300      # shorter jumps are ignored
MAX_SPEED_KMH = 900      # faster than an airliner


def risk_mode() -> str:
    """'off' = do nothing, 'shadow' = score and record only (default), 'enforce' = routes act on the result."""
    mode = str(current_app.config.get("RISK_MODE", "shadow")).lower()
    return mode if mode in ("off", "shadow", "enforce") else "shadow"


def action_to_apply(result) -> str:
    """What a route should act on: always 'allow' outside enforce mode or if scoring failed."""
    if result is None or risk_mode() != "enforce":
        return "allow"
    return result["policy_action"]


def _local_hour() -> int:
    name = current_app.config.get("APP_TIMEZONE", "UTC")
    try:
        return datetime.now(ZoneInfo(name)).hour
    except ZoneInfoNotFoundError:
        log.warning("time zone %r not found, using UTC", name)
        return datetime.now(timezone.utc).hour


def _device_fields() -> dict:
    ua_string = (request.user_agent.string or "")[:255]
    fields = {"device_info": ua_string, "browser_info": None, "os_info": None}
    if parse_user_agent and ua_string:
        ua = parse_user_agent(ua_string)
        fields["browser_info"] = (ua.browser.family or "")[:255] or None
        fields["os_info"] = (ua.os.family or "")[:255] or None
    return fields


def _known_countries(user_id) -> list:
    rows = (db.session.query(LoginEvent.country)
            .filter(LoginEvent.u_id == user_id, LoginEvent.success.is_(True), LoginEvent.country.isnot(None))
            .distinct())
    return [c for (c,) in rows]


def _km(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = radians(lat1), radians(lat2)
    a = sin((p2 - p1) / 2) ** 2 + cos(p1) * cos(p2) * sin(radians(lon2 - lon1) / 2) ** 2
    return 12742 * asin(sqrt(a))


def _impossible_travel(user_id, lat, lon, country=None) -> bool:
    """True if getting from this user's last successful login to here would need an unrealistic speed."""
    if lat is None or lon is None:
        return False
    last = (LoginEvent.query
            .filter(LoginEvent.u_id == user_id, LoginEvent.success.is_(True), LoginEvent.latitude.isnot(None))
            .order_by(LoginEvent.created_at.desc()).first())
    if last is None:
        return False
    hours = (datetime.now(timezone.utc) - last.created_at).total_seconds() / 3600
    km = _km(last.latitude, last.longitude, lat, lon)
    if last.country == country and km < 1500:
        return False                      # same country: the coordinates are only approximate
    return km > MIN_TRAVEL_KM and km / max(hours, 0.01) > MAX_SPEED_KMH


def record_login_event(user, method, *, success, known_device, trusted_device_id=None):

    mode = risk_mode()
    if mode == "off":
        return None
    ip = client_ip() or "unknown"
    country, lat, lon = client_location()
    if country is None:                      # not on Vercel, e.g. localhost
        country, lat, lon = lookup_ip(ip)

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
            impossible_travel=_impossible_travel(user.user_id, lat, lon, country),
        )
    except Exception:
        log.exception("risk evaluation failed")
        return None

    try:
        db.session.add(LoginEvent(
            u_id=user.user_id,
            login_method=method,
            success=success,
            ip_address=ip,
            country=country,
            latitude=lat,
            longitude=lon,
            trusted_device_id=trusted_device_id,
            features={**result["features"],
                      "model_score": result["model_score"],
                      "rule_score": result["rule_score"]},
            risk_score=result["rule_score"],
            decision=result["decision"],
            floor_reasons=result["floor_reasons"],
            policy_action=result["policy_action"],
            enforced=(mode == "enforce"),
            **_device_fields(),
        ))
        db.session.commit()
        return result
    except Exception:
        db.session.rollback()
        log.exception("saving login event failed")
        return None