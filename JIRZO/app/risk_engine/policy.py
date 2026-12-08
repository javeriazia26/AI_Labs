def apply_policy(decision: str, login: dict, two_factor_enabled: bool) -> str:
    if decision in ("block", "locked"):
        return "deny"

    new_device = login.get("new_device", 0) == 1

    # Model unsure but suspicious: ask for the code, or nudge toward 2FA
    if decision == "step_up_mfa":
        return "require_totp" if two_factor_enabled else "suggest_2fa"

    # Unusual but not certain: flag and notify, no challenge.
    # A 2FA user on a new device still has to verify it (current route behavior).
    if decision == "review":
        if two_factor_enabled and new_device:
            return "require_totp"
        return "allow_and_alert"

    # decision == "allow"
    if new_device:
        return "require_totp" if two_factor_enabled else "allow_and_alert"
    return "allow"