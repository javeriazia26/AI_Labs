from collections import Counter
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import Blueprint, current_app, render_template, session

from app import db
from app.models import LoginEvent, Notification, TrustedDevice, User
from app.routes.user.user import user_required

dash_bp = Blueprint("dash", __name__)

LABELS = {"allow": "Normal", "step_up_mfa": "Unusual", "review": "Review", "block": "Blocked", "locked": "Locked"}
LEVELS = {"allow": "Low", "step_up_mfa": "Medium", "review": "High", "block": "High", "locked": "High"}


def _tz():
    try:
        return ZoneInfo(current_app.config.get("APP_TIMEZONE", "UTC"))
    except ZoneInfoNotFoundError:
        return timezone.utc


def _aware_utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _format_time(value, tz):
    value = _aware_utc(value).astimezone(tz)
    hour = value.hour % 12 or 12
    suffix = "AM" if value.hour < 12 else "PM"
    return f"{value:%b %d}, {hour}:{value.minute:02d} {suffix}"


@dash_bp.route("/dashboard")
def user_dash():
    denied = user_required()
    if denied:
        return denied
    user = db.session.get(User, session["user_id"])
    tz = _tz()
    now = datetime.now(timezone.utc)
    events = (LoginEvent.query
              .filter(LoginEvent.u_id == user.user_id, LoginEvent.created_at >= now - timedelta(days=30))
              .order_by(LoginEvent.created_at.asc()).all())

    def device(e):
        return " on ".join(filter(None, [e.browser_info, e.os_info])) or (e.device_info or "Unknown")[:40]

    rows = [{
        "time": _format_time(e.created_at, tz),
        "country": e.country or "-", "ip": e.ip_address or "-", "device": device(e),
        "score": e.risk_score, "label": LABELS.get(e.decision, "-"), "decision": e.decision or "",
        "ok": e.success,
    } for e in reversed(events[-10:])]

    alert_rows = [{
        "title": a.n_title,
        "description": a.n_des,
        "time": _format_time(a.n_time, tz),
    } for a in Notification.query.filter_by(u_id=user.user_id, notification_type="security")
         .order_by(Notification.n_time.desc()).limit(6).all()]

    hours = [0] * 24
    daily = [0] * 30
    for e in events:
        event_time = _aware_utc(e.created_at)
        local = event_time.astimezone(tz)
        if e.success:
            hours[local.hour] += 1
        daily[min(29, max(0, (now - event_time).days))] += 1
    scored = [e for e in events if e.risk_score is not None]
    latest = events[-1] if events else None
    ips = {}
    for e in events:
        ips[e.ip_address] = ips.get(e.ip_address, 0) + 1

    chart = {
        "series": [{"t": _aware_utc(e.created_at).timestamp() * 1000, "s": e.risk_score} for e in scored],
        "hours": hours, "daily": list(reversed(daily)),
        "score": scored[-1].risk_score if scored else None,
    }
    return render_template(
        "user/dash.html", user=user, chart=chart, rows=rows,
        level=LEVELS.get(latest.decision, "Low") if latest else "Low",
        total=len(events), flagged=sum(1 for e in events if e.decision not in (None, "allow")),
        devices=TrustedDevice.query.filter_by(u_id=user.user_id).order_by(TrustedDevice.last_used_at.desc()).all(),
        ips=sorted(ips.items(), key=lambda kv: -kv[1])[:5],
        countries=Counter(e.country for e in events if e.country).most_common(5),
        alerts=alert_rows,
        unread=Notification.query.filter_by(u_id=user.user_id, is_read=False).count(),
    )