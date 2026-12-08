import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import precision_score, recall_score
from sklearn.tree import DecisionTreeClassifier, export_text

SAMPLE_PATH = "rba_sample_features.csv"
OUT_MODEL = "model_new.joblib"
FEATURES = ["new_device", "new_country", "unusual_hour", "failed_attempts"]
CUTOFF = 30          # same "step_up_mfa or worse" line the engine uses

try:
    from app.risk_engine.rules import WEIGHTS
except Exception:    # run outside the project: same numbers as rules.py
    print("(could not import rules.py, using a copy of the weights)")
    WEIGHTS = {"new_device": 25, "new_country": 20, "unusual_hour": 10, "failed_attempts": 7}

df = pd.read_csv(SAMPLE_PATH)
df["is_ato"] = df["is_ato"].astype(bool)

train_all = df[df["split"] == "train"]
test_all = df[df["split"] == "test"]

# The lockout rule (5+ failures) runs before the model, so the model never sees those rows.
train = train_all[train_all["rule_locked"] == 0]
test_model = test_all[test_all["rule_locked"] == 0]
print(f"train rows: {len(train):,} ({int(train['label'].sum()):,} suspicious)")
print(f"test rows:  {len(test_all):,} ({int(test_all['label'].sum()):,} suspicious, "
      f"{int(test_all['is_ato'].sum())} takeovers)")
print(f"test rows caught by the lockout rule alone: {int(test_all['rule_locked'].sum()):,}")

# ---------------- model ----------------
model = DecisionTreeClassifier(max_depth=5, min_samples_leaf=50, random_state=42)
model.fit(train[FEATURES], train["label"])

print("\nLearned rules:\n")
print(export_text(model, feature_names=FEATURES))
print("Feature importance:",
      {f: round(float(i), 3) for f, i in zip(FEATURES, model.feature_importances_)})

# ---------------- compare on the SAME rows ----------------
def points(frame):
    return sum(WEIGHTS[f] * frame[f] for f in FEATURES).clip(upper=100)

locked = test_all["rule_locked"] == 1
floor = test_all["new_country"] == 1                      # the only floor rule these 4 features can trigger
model_score = pd.Series(model.predict_proba(test_all[FEATURES])[:, 1] * 100, index=test_all.index)

systems = {
    "lockout only":            locked,
    "rules (lockout+floor+points)": locked | floor | (points(test_all) >= CUTOFF),
    "model (lockout+floor+model)":  locked | floor | (model_score >= CUTOFF),
}

y = test_all["label"]
ato = test_all["is_ato"]
print(f"\nWhole test split, cutoff {CUTOFF}. A login is 'flagged' if the system would not plainly allow it.")
print(f"{'system':<32}{'flagged%':>9}{'recall':>8}{'precision':>10}{'takeovers caught':>18}")
for name, flag in systems.items():
    f = flag.astype(int)
    print(f"{name:<32}{f.mean()*100:>8.1f}%{recall_score(y, f):>8.2f}"
          f"{precision_score(y, f, zero_division=0):>10.2f}"
          f"{int((flag & ato).sum()):>11} / {int(ato.sum())}")

print("\nModel only, on rows the lockout does not catch (cutoff table):")
y2 = test_model["label"]
s2 = pd.Series(model.predict_proba(test_model[FEATURES])[:, 1] * 100, index=test_model.index)
print("cutoff | flagged% | recall | precision")
for c in [10, 20, 30, 40, 50, 60, 70, 80]:
    p = (s2 >= c).astype(int)
    print(f"{c:>6} | {p.mean()*100:7.1f}% | {recall_score(y2, p):.2f}   | "
          f"{precision_score(y2, p, zero_division=0):.2f}")
print(f"\nShare of suspicious rows in this test set: {y2.mean()*100:.1f}% "
      f"(real traffic would have far fewer, so real precision is lower)")

joblib.dump(model, OUT_MODEL)
print(f"\nSaved {OUT_MODEL} (not copied into your app)")
