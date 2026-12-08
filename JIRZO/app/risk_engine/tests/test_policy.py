
from app.risk_engine.policy import apply_policy


def login(**overrides):
    base = {"new_device": 0, "new_country": 0, "impossible_travel": 0,
            "unusual_hour": 0, "failed_attempts": 0, "otp_requests": 0,
            "ip_is_vpn": 0}
    base.update(overrides)
    return base


# ---------------- user WITH 2FA: no review is tolerated ----------------
def test_2fa_user_review_is_flagged_without_challenge():
    # review = unusual but not certain: flag and notify, no code requested
    assert apply_policy("review", login(), True) == "allow_and_alert"


def test_2fa_user_review_on_new_device_still_requires_totp():
    assert apply_policy("review", login(new_device=1), True) == "require_totp"


def test_2fa_user_step_up_requires_totp():
    assert apply_policy("step_up_mfa", login(), True) == "require_totp"


def test_2fa_user_new_device_requires_totp_even_if_allowed():
    assert apply_policy("allow", login(new_device=1), True) == "require_totp"


def test_2fa_user_known_device_allow_goes_through():
    assert apply_policy("allow", login(), True) == "allow"


# ---------------- user WITHOUT 2FA: let in, alert when unusual ----------------
def test_no_2fa_review_is_allowed_with_alert():
    assert apply_policy("review", login(), False) == "allow_and_alert"


def test_no_2fa_new_device_alerts_even_if_allowed():
    assert apply_policy("allow", login(new_device=1), False) == "allow_and_alert"


def test_no_2fa_clean_login_is_allowed_silently():
    assert apply_policy("allow", login(), False) == "allow"


# ---------------- block and locked are denied for everyone ----------------
def test_block_is_denied_with_2fa():
    assert apply_policy("block", login(), True) == "deny"


def test_block_is_denied_without_2fa():
    assert apply_policy("block", login(), False) == "deny"


def test_locked_is_denied_with_2fa():
    assert apply_policy("locked", login(), True) == "deny"


def test_locked_is_denied_without_2fa():
    assert apply_policy("locked", login(), False) == "deny"