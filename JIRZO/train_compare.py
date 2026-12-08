
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (accuracy_score, average_precision_score, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.tree import DecisionTreeClassifier

SAMPLE_PATH = "rba_sample_features.csv"
SETS = {
    "4 features (current)": ["new_device", "new_country", "unusual_hour", "failed_attempts"],
    "6 features (+bot, +history)": ["new_device", "new_country", "unusual_hour", "failed_attempts",
                                    "is_bot", "prior_logins"],
}

df = pd.read_csv(SAMPLE_PATH)
df["is_ato"] = df["is_ato"].astype(bool)
train = df[(df["split"] == "train") & (df["rule_locked"] == 0)].reset_index(drop=True)
test = df[(df["split"] == "test") & (df["rule_locked"] == 0)].reset_index(drop=True)
print(f"train {len(train):,} rows | test {len(test):,} rows ({int(test['label'].sum()):,} suspicious, "
      f"{int(test['is_ato'].sum())} takeovers) | bot logins in sample: {int(df['is_bot'].sum()):,}\n")


def new_tree():
    return DecisionTreeClassifier(max_depth=5, min_samples_leaf=50, random_state=42, class_weight="balanced")


results = {}
for name, feats in SETS.items():
    # cutoff chosen from out-of-fold scores on train users (grouped, so a user never sits on both sides)
    oof = cross_val_predict(new_tree(), train[feats], train["label"], groups=train["user"],
                            cv=GroupKFold(n_splits=5), method="predict_proba")[:, 1]
    cuts = np.unique(np.round(oof, 3))
    f1s = [f1_score(train["label"], oof >= c) for c in cuts]
    cut = float(cuts[int(np.argmax(f1s))])

    model = new_tree().fit(train[feats], train["label"])
    score = model.predict_proba(test[feats])[:, 1]
    flag = score >= cut
    y = test["label"].to_numpy()
    ato = test["is_ato"].to_numpy()
    results[name] = (model, feats, cut)
    print(f"--- {name}")
    print(f"  ROC AUC {roc_auc_score(y, score):.3f} | PR AUC {average_precision_score(y, score):.3f} "
          f"(base rate {y.mean():.3f})")
    print(f"  cutoff {cut:.3f} (chosen on train) -> flagged {flag.mean()*100:.1f}% | "
          f"accuracy {accuracy_score(y, flag)*100:.1f}% | precision {precision_score(y, flag, zero_division=0):.2f} | "
          f"recall {recall_score(y, flag):.2f} | F1 {f1_score(y, flag):.2f} | "
          f"takeovers caught {int((flag & ato).sum())} / {int(ato.sum())}")
    if "prior_logins" in feats:
        imp = {f: round(float(i), 3) for f, i in zip(feats, model.feature_importances_)}
        print("  importance:", imp)
    print()

# ---- same flag rate for both sets: what does each catch when it may flag only the top X% of logins? ----
y = test["label"].to_numpy()
ato = test["is_ato"].to_numpy()
print(f"Matched flag rates (test users, base rate {y.mean():.3f}):")
print(f"{'features':<30}{'target':>7}{'flagged':>9}{'precision':>10}{'lift':>6}{'recall':>8}{'takeovers':>11}")
for rate in (0.05, 0.10, 0.20):
    for name, (model, feats, _) in results.items():
        sc = model.predict_proba(test[feats])[:, 1]
        flag = sc >= np.quantile(sc, 1 - rate)      # ties in a tree's scores can flag a bit more than the target
        prec = precision_score(y, flag, zero_division=0)
        print(f"{name:<30}{rate*100:>6.0f}%{flag.mean()*100:>8.1f}%{prec:>10.2f}{prec / y.mean():>6.2f}"
              f"{recall_score(y, flag):>8.2f}{int((flag & ato).sum()):>8} / {int(ato.sum())}")
print()

joblib.dump(results["6 features (+bot, +history)"][0], "model_6feat.joblib")
print("Saved model_6feat.joblib (not copied into your app)")