from pathlib import Path

import joblib
import pandas as pd

MODEL_PATH = Path(__file__).parent / "model.joblib"

# Shared feature list, used by training. Shrink it to the four dataset
# features only AFTER you retrain, or the saved model won't match.
FEATURES = ["new_device", "new_country", "impossible_travel", "unusual_hour",
            "failed_attempts", "otp_requests", "ip_is_vpn"]

_model = None


def _get_model():
    global _model
    if _model is None:
        _model = joblib.load(MODEL_PATH)
    return _model


def predict_risk(login: dict) -> int:
    model = _get_model()
    columns = list(model.feature_names_in_)
    missing = [c for c in columns if c not in login]
    if missing:
        raise ValueError(f"login is missing model features: {missing}")
    row = pd.DataFrame([login])[columns]
    return round(model.predict_proba(row)[0][1] * 100)