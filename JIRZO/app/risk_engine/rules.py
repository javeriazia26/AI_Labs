# rules.py
MAX_FAILED_PASSWORDS = 5
MAX_OTP_REQUESTS = 3


DECISION_ORDER = ["allow", "step_up_mfa", "review", "block", "locked"]

def stricter(a: str, b: str) -> str:
    """Return whichever decision is more severe."""
    return a if DECISION_ORDER.index(a) >= DECISION_ORDER.index(b) else b

FLOOR_RULES = [
    # single dangerous signals
    {
        "name": "impossible_travel",
        "when": lambda l: l.get("impossible_travel", 0) == 1,
        "floor": "review",
    },
    {
        "name": "new_country",
        "when": lambda l: l.get("new_country", 0) == 1,
        "floor": "review",
    },
    # combination: each is minor alone, together they look like an attack
    {
        "name": "vpn_with_failed_login_and_otp",
        "when": lambda l: (
            l.get("failed_attempts", 0) >= 1
            and l.get("otp_requests", 0) >= 1
            and l.get("ip_is_vpn", 0) == 1
        ),
        "floor": "review",
    },
    {
        "name": "too_many_failed_passwords",
        "when": lambda l: l.get("failed_attempts", 0) >= MAX_FAILED_PASSWORDS,
        "floor": "locked",
    },
    {
        "name": "too_many_otp_requests",
        "when": lambda l: l.get("otp_requests", 0) >= MAX_OTP_REQUESTS,
        "floor": "locked",
    },
    
]


WEIGHTS = {
    "new_device": 25,
    "new_country": 20,
    "impossible_travel": 30,
    "unusual_hour": 10,
    "failed_attempts": 7,   # per failed attempt
    "otp_requests": 5,      # per OTP request
    "ip_is_vpn": 12,
}



def rule_points(login: dict) -> dict:
    breakdown = {}
    for feature, weight in WEIGHTS.items():
        value = login.get(feature, 0)
        if value:
            breakdown[feature] = weight * value
    total = min(sum(breakdown.values()), 100)
    return {"total": total, "breakdown": breakdown}


def floor_decision(login: dict):
    """Return (minimum_decision, reasons) from single and combined signals."""
    floor = "allow"
    reasons = []
    for rule in FLOOR_RULES:
        if rule["when"](login):
            reasons.append(rule["name"])
            if DECISION_ORDER.index(rule["floor"]) > DECISION_ORDER.index(floor):
                floor = rule["floor"]
    return floor, reasons