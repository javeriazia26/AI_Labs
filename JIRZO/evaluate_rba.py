import logging

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score

import app.risk_engine.engine as engine
from app.risk_engine.model import MODEL_PATH

logging.disable(logging.CRITICAL)
SAMPLE_PATH = "rba_sample_features.csv"
FEATURES = ["new_device", "new_country", "unusual_hour", "failed_attempts"]

df = pd.read_csv(SAMPLE_PATH)
df["is_ato"] = df["is_ato"].astype(bool)
test = df[df["split"] == "test"].reset_index(drop=True)
y = test["label"].to_numpy()
ato = test["is_ato"].to_numpy()
print(f"test rows: {len(test):,} | suspicious: {int(y.sum()):,} ({y.mean()*100:.1f}%) | takeovers: {int(ato.sum())}")
print(f"do-nothing baseline (call everything normal): accuracy {(1 - y.mean())*100:.1f}%\n")


def decide_all(frame):
    """Run the real engine on every row. Flagged = anything other than a plain allow."""
    flags = []
    for row in frame[FEATURES].to_dict("records"):
        login = {**row, "impossible_travel": 0, "otp_requests": 0, "ip_is_vpn": 0}
        flags.append(engine.score_login(login)["decision"] != "allow")
    return pd.Series(flags).astype(int).to_numpy()


def row(name, truth, flag, takeovers=None):
    caught = "" if takeovers is None else f"{int((flag.astype(bool) & takeovers).sum()):>4} / {int(takeovers.sum())}"
    print(f"{name:<40}{accuracy_score(truth, flag)*100:>8.1f}%{precision_score(truth, flag, zero_division=0):>10.2f}"
          f"{recall_score(truth, flag):>8.2f}{f1_score(truth, flag):>7.2f}{caught:>12}")


print(f"{'system':<40}{'accuracy':>9}{'precision':>10}{'recall':>8}{'F1':>7}{'takeovers':>12}")

# 1. Model alone, only on rows the lockout does not catch (the model never sees the others)
model = joblib.load(MODEL_PATH)
free = test[test["rule_locked"] == 0]
score = model.predict_proba(free[FEATURES])[:, 1] * 100
for cut in (30, 40):
    row(f"model alone, cutoff {cut} (unlocked rows)", free["label"].to_numpy(), (score >= cut).astype(int),
        free["is_ato"].to_numpy())

# 2. Rules alone: the real engine with the model switched off
real_predict = engine.predict_risk
engine.predict_risk = lambda login: 0
rules_flag = decide_all(test)
row("rules alone (whole test split)", y, rules_flag, ato)

# 3. Hybrid: the real engine as the app runs it
engine.predict_risk = real_predict
hybrid_flag = decide_all(test)
row("hybrid: rules + model (whole test split)", y, hybrid_flag, ato)

raised = int(((hybrid_flag == 1) & (rules_flag == 0)).sum())
print(f"\nLogins the model raised on top of the rules: {raised:,} of {len(test):,}")
print(f"Extra suspicious logins among them: {int(((hybrid_flag == 1) & (rules_flag == 0) & (y == 1)).sum()):,}")
print(f"Extra takeovers among them: {int(((hybrid_flag == 1) & (rules_flag == 0) & ato).sum())}")