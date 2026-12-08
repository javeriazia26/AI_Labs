def build_login_features(*, login_method, known_device, country, known_countries,
                         login_hour, password_attempts, otp_requests,
                         ip_is_vpn=False, impossible_travel=False):
    if login_method == "google":
        failed, otps = 0, 0
    else:
        failed, otps = password_attempts, otp_requests

    # no history yet (first login) or country lookup failed -> don't flag
    new_country = bool(known_countries) and country is not None and country not in known_countries

    return {
        "login_method": login_method,
        "new_device": 0 if known_device else 1,
        "new_country": int(new_country),
        "impossible_travel": int(impossible_travel),
        "unusual_hour": int(login_hour < 6 or login_hour >= 23),
        "failed_attempts": failed,
        "otp_requests": otps,
        "ip_is_vpn": int(ip_is_vpn),
    }