from app.risk_engine import engine
from app.risk_engine.engine import score_login
from app.risk_engine.rules import stricter


def make(**overrides):
    """A clean login (everything normal). Override only what a test needs."""
    login = {
        "new_device": 0,
        "new_country": 0,
        "impossible_travel": 0,
        "unusual_hour": 0,
        "failed_attempts": 0,
        "otp_requests": 0,
        "ip_is_vpn": 0,
    }
    login.update(overrides)
    return login


def at_least(decision, minimum):
    """True if `decision` is the same as or stricter than `minimum`."""
    return stricter(decision, minimum) == decision


# ------------------------------------------------------------
# Lockout rules (certain: they come from rules, not the model)
# ------------------------------------------------------------
def test_five_failed_passwords_locks():
    assert score_login(make(failed_attempts=5))["decision"] == "locked"


def test_four_failed_passwords_does_not_lock():
    assert score_login(make(failed_attempts=4))["decision"] != "locked"


def test_three_otp_requests_locks():
    assert score_login(make(otp_requests=3))["decision"] == "locked"


def test_two_otp_requests_does_not_lock():
    assert score_login(make(otp_requests=2))["decision"] != "locked"


def test_lockout_wins_over_everything_else():
    result = score_login(make(new_device=1, new_country=1, impossible_travel=1,
                              unusual_hour=1, ip_is_vpn=1, failed_attempts=5))
    assert result["decision"] == "locked"



def test_lockout_returns_empty_scores():
    result = engine.score_login(make(failed_attempts=5))
    assert result["decision"] == "locked"
    assert result["rule_score"] is None
    assert result["breakdown"] == {}


def test_lockout_never_calls_the_model(monkeypatch):
    def boom(login):
        raise AssertionError("model was called for a locked login")

    # patch the name inside engine.py, which is where score_login looks it up
    monkeypatch.setattr(engine, "rule_points", boom)

    result = engine.score_login(make(failed_attempts=5))
    assert result["decision"] == "locked"


# ------------------------------------------------------------
# Floor rules (certain: the decision can't be below the floor)
# ------------------------------------------------------------
def test_new_country_alone_is_at_least_review():
    result = score_login(make(new_country=1))
    assert at_least(result["decision"], "review")
    assert "new_country" in result["floor_reasons"]


def test_impossible_travel_alone_is_at_least_review():
    result = score_login(make(impossible_travel=1))
    assert at_least(result["decision"], "review")
    assert "impossible_travel" in result["floor_reasons"]


def test_vpn_with_failed_login_and_otp_is_at_least_review():
    result = score_login(make(ip_is_vpn=1, failed_attempts=1, otp_requests=1))
    assert at_least(result["decision"], "review")
    assert "vpn_with_failed_login_and_otp" in result["floor_reasons"]


# ------------------------------------------------------------
# Signals that must NOT trigger a floor on their own
# ------------------------------------------------------------
def test_vpn_alone_has_no_floor():
    result = score_login(make(ip_is_vpn=1))
    assert result["floor_reasons"] == []


def test_failed_plus_otp_without_vpn_has_no_floor():
    result = score_login(make(failed_attempts=1, otp_requests=1))
    assert result["floor_reasons"] == []


def test_new_device_alone_has_no_floor():
    # The engine doesn't force a decision for a new device by itself.
    # Whether a 2FA user must verify it is decided later in policy.py.
    result = score_login(make(new_device=1))
    assert result["floor_reasons"] == []


# ------------------------------------------------------------
# Model-dependent (verify these against your actual model)
# ------------------------------------------------------------
def test_clean_login_is_allowed():
    result = score_login(make())
    assert result["decision"] == "allow"
    assert result["source"] == "points"
    
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("PASS", name)
            except AssertionError:
                print("FAIL", name)