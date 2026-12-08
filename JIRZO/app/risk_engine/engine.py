import logging
from datetime import datetime, timezone

from app.risk_engine.features import build_login_features
from app.risk_engine.model import predict_risk
from app.risk_engine.policy import apply_policy
from app.risk_engine.rules import rule_points, floor_decision, stricter


log = logging.getLogger(__name__)


MODEL_ESCALATE_AT = 40


def decision_from_score(score: int) -> str:
    if score < 30:
        return "allow"
    if score < 60:
        return "step_up_mfa"
    if score < 80:
        return "review"
    return "block"


def model_second_opinion(login: dict):
    
    try:
        score = predict_risk(login)
    except Exception:
        log.exception("risk model failed, using rules only")
        return None, "allow"
    return score, ("step_up_mfa" if score >= MODEL_ESCALATE_AT else "allow")


def score_login(login: dict) -> dict:
    
    floor, floor_reasons = floor_decision(login)

    
    if floor == "locked":
        return {
            "decision": "locked",
            "source": "hard_rule",
            "floor_reasons": floor_reasons,
            "rule_score": None,
            "model_score": None,
            "breakdown": {},
        }

    points = rule_points(login)
    points_decision = decision_from_score(points["total"])
    model_score, model_decision = model_second_opinion(login)

    rules_decision = stricter(points_decision, floor)
    final = stricter(rules_decision, model_decision)

    if final != rules_decision:
        source = "model"          
    elif final != points_decision:
        source = "hard_rule"      
    else:
        source = "points"

    return {
        "decision": final,
        "source": source,
        "floor_reasons": floor_reasons,
        "rule_score": points["total"],
        "model_score": model_score,
        "breakdown": points["breakdown"],
    }


def evaluate_login(*, login_method, known_device, password_attempts, otp_requests,
                   two_factor_enabled, login_hour=None, country=None,
                   known_countries=(), ip_is_vpn=False, impossible_travel=False) -> dict:
    
    if login_hour is None:
        login_hour = datetime.now(timezone.utc).hour  # pass the user's LOCAL hour instead

    features = build_login_features(
        login_method=login_method, known_device=known_device, country=country,
        known_countries=known_countries, login_hour=login_hour,
        password_attempts=password_attempts, otp_requests=otp_requests,
        ip_is_vpn=ip_is_vpn, impossible_travel=impossible_travel,
    )
    result = score_login(features)
    result["features"] = features
    result["policy_action"] = apply_policy(result["decision"], features, two_factor_enabled)
    return result