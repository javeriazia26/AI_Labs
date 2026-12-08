from app.risk_engine.features import build_login_features

MODEL_FEATURES = ["new_device", "new_country", "impossible_travel",
                  "unusual_hour", "failed_attempts", "otp_requests", "ip_is_vpn"]


def build(**overrides):
    """A normal password login. Override only what a test needs."""
    args = dict(
        login_method="password",
        known_device=True,
        country="PK",
        known_countries=["PK"],
        login_hour=14,
        password_attempts=0,
        otp_requests=0,
    )
    args.update(overrides)
    return build_login_features(**args)


# ---------------- login method ----------------
def test_google_login_ignores_password_and_otp_counters():
    f = build(login_method="google", password_attempts=4, otp_requests=2)
    assert f["failed_attempts"] == 0
    assert f["otp_requests"] == 0


def test_password_login_uses_the_counters():
    f = build(login_method="password", password_attempts=4, otp_requests=2)
    assert f["failed_attempts"] == 4
    assert f["otp_requests"] == 2


def test_login_method_is_kept_in_the_result():
    assert build(login_method="google")["login_method"] == "google"


# ---------------- device ----------------
def test_known_device_is_not_new():
    assert build(known_device=True)["new_device"] == 0


def test_unknown_device_is_new():
    assert build(known_device=False)["new_device"] == 1


# ---------------- country ----------------
def test_known_country_is_not_new():
    assert build(country="PK", known_countries=["PK", "AE"])["new_country"] == 0


def test_unseen_country_is_new():
    assert build(country="US", known_countries=["PK"])["new_country"] == 1


def test_first_login_with_no_history_is_not_flagged():
    assert build(country="PK", known_countries=[])["new_country"] == 0


def test_unknown_country_lookup_is_not_flagged():
    assert build(country=None, known_countries=["PK"])["new_country"] == 0


# ---------------- hour ----------------
def test_afternoon_is_not_unusual():
    assert build(login_hour=14)["unusual_hour"] == 0


def test_3am_is_unusual():
    assert build(login_hour=3)["unusual_hour"] == 1


def test_hour_boundaries():
    assert build(login_hour=5)["unusual_hour"] == 1    # still night
    assert build(login_hour=6)["unusual_hour"] == 0    # morning starts
    assert build(login_hour=22)["unusual_hour"] == 0   # still evening
    assert build(login_hour=23)["unusual_hour"] == 1   # night starts


# ---------------- pass-through signals ----------------
def test_vpn_and_impossible_travel_are_passed_through_as_numbers():
    f = build(ip_is_vpn=True, impossible_travel=True)
    assert f["ip_is_vpn"] == 1
    assert f["impossible_travel"] == 1


def test_defaults_are_zero():
    f = build()
    assert f["ip_is_vpn"] == 0
    assert f["impossible_travel"] == 0


# ---------------- shape of the result ----------------
def test_result_has_every_model_feature():
    f = build()
    for name in MODEL_FEATURES:
        assert name in f


def test_all_model_features_are_plain_numbers():
    f = build(known_device=False, country="US", ip_is_vpn=True)
    for name in MODEL_FEATURES:
        assert isinstance(f[name], int)