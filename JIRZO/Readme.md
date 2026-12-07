# Jirzo – Risk-Based Login Security

Jirzo is a Flask web application that uses a hybrid approach to detect suspicious login activity. Instead of relying only on passwords and traditional authentication checks, it evaluates each login attempt using security rules and a machine-learning model.

The risk engine considers factors such as unfamiliar devices, unusual login times, failed attempts, and login history. Based on the calculated risk, it decides whether to allow the login, request additional verification, flag the activity, or block access.

**Project status: In progress**

The risk engine, database schema, and login-event recording are implemented and tested. I'm currently integrating the engine with the application's authentication routes.

---

## Contents

1. What Jirzo Does
2. How Login Risk Is Evaluated
3. The Risk Engine
4. Machine-Learning Model
5. Dataset and Source
6. How IP Addresses Are Used
7. Database Design
8. Project Structure
9. Setup and Installation
10. Retraining the Model
11. Project Progress
12. Limitations
13. Security Notes

---

## What Jirzo Does

Jirzo includes the following authentication and security features:

- Email and password registration and login, along with Google sign-in.
- Email verification and password reset using one-time codes.
- Account lockouts after repeated failed password attempts or excessive OTP requests.
- Trusted-device management to recognize previously verified devices.
- Authenticator-app-based two-factor authentication (TOTP).
- A risk engine that evaluates login attempts and determines the appropriate security response.
- Login-event tracking through the `login_events` table.
- Audit logs for important account activities.
- In-app security notifications and email alerts.

The main goal is to add an additional layer of protection without making every login unnecessarily complicated.

---

## How a Login Is Evaluated

Every login attempt passes through the following checks:

1. **Lockout check:** The system first checks whether the account has reached its failed-password or OTP request limit.
2. **Floor rules:** Certain high-risk conditions automatically set a minimum security decision.
3. **Risk scoring:** Different login signals contribute points to an overall risk score.
4. **Machine-learning prediction:** The model provides a second opinion and can increase the risk level when necessary.
5. **Security policy:** The final decision is converted into an action based on the user's two-factor authentication settings.
6. **Event recording:** The login attempt and its evaluation results are saved in the database.

The system always follows the most serious decision produced by the risk rules and model. Lockouts are handled separately and take priority.

### Shadow Mode

The engine initially runs in shadow mode. This means it evaluates and records login attempts, but its decisions do not affect the actual login process.

Each event is saved with `enforced = false`. This makes it possible to review the engine's decisions against real application activity before allowing it to control authentication.

---

## The Risk Engine

The risk engine is located in `app/risk_engine/`. It combines account lockouts, predefined security rules, weighted risk scoring, and machine-learning predictions.

### Lockouts and Rate Limiting

| Rule | Limit | Result |
|---|---|---|
| Consecutive failed passwords | 5 | Account locked for one day |
| OTP requests | 3 | Account locked |

These checks run before risk scoring. If an account is locked, the machine-learning model is not called.

### Floor Rules

Some login conditions are serious enough to require additional attention, regardless of the calculated score.

| Rule | Condition | Minimum decision |
|---|---|---|
| `impossible_travel` | Login locations change too quickly for realistic travel | `review` |
| `new_country` | Login comes from a country not previously seen for the user | `review` |
| `vpn_with_failed_login_and_otp` | VPN usage combined with a failed login and an OTP request | `review` |

### Weighted Risk Scoring

Each detected signal adds points to the login's risk score. The final score is capped at 100.

| Signal | Points |
|---|---:|
| `new_device` | 25 |
| `new_country` | 20 |
| `impossible_travel` | 30 |
| `unusual_hour` | 10 |
| `failed_attempts` | 7 per attempt |
| `otp_requests` | 5 per request |
| `ip_is_vpn` | 12 |

The score determines the initial security decision:

| Risk Score | Decision |
|---|---|
| Below 30 | `allow` |
| 30–59 | `step_up_mfa` |
| 60–79 | `review` |
| 80–100 | `block` |

### Converting Decisions into Actions

The final action also depends on whether the user has enabled two-factor authentication.

| Decision | With 2FA | Without 2FA |
|---|---|---|
| `allow` (known device) | `allow` | `allow` |
| `allow` (new device) | `require_totp` | `allow_and_alert` |
| `step_up_mfa` | `require_totp` | `suggest_2fa` |
| `review` | `allow_and_alert` (or `require_totp` on a new device) | `allow_and_alert` |
| `block` or `locked` | `deny` | `deny` |

For example, a user logging in from a new device with 2FA enabled may be asked to verify their identity using an authenticator code. If a login is flagged for review, the system can allow access while sending a security alert.

### Engine Entry Point

The authentication routes use a single function to evaluate login attempts:

```python
from app.risk_engine.engine import evaluate_login

result = evaluate_login(
    login_method="password",  # or "google"
    known_device=True,
    password_attempts=user.password_attempt,
    otp_requests=user.otp_resend_count,
    two_factor_enabled=user.two_factor_enabled,
    login_hour=local_hour,
    country=None,
    known_countries=[],
)
```

The function returns a consistent set of results, including the final decision, risk score, model score, triggered rules, feature values, and selected policy action.

If the machine-learning model encounters an error, the exception is logged and the rule-based engine continues working independently. This prevents model-related issues from interrupting the login process.

---

## Machine-Learning Model

Jirzo uses a Decision Tree Classifier from scikit-learn as a second layer of login risk evaluation.

The model does not replace the security rules. It works alongside them and can only increase the security requirements for a login. It cannot reduce an existing risk decision or override a lockout.

### Model Features

The deployed model uses four behavioural features. These features are calculated using the user's previous login history rather than future activity.

| Feature | Description |
|---|---|
| `new_device` | Checks whether the browser and operating system combination has appeared in an earlier successful login. Browser and OS version numbers are ignored. A user's first login is not automatically considered a new-device event. |
| `new_country` | Checks whether the country has appeared in the user's previous successful logins. |
| `unusual_hour` | Identifies logins before 06:00 or from 23:00 onward. |
| `failed_attempts` | Counts consecutive failed logins since the user's last successful login. |

Logins with five or more failed attempts are excluded from model training because the application's lockout mechanism handles those cases separately.

### Model Settings

```python
DecisionTreeClassifier(
    max_depth=5,
    min_samples_leaf=50,
    random_state=42
)
```

The deployed model uses the original class distribution of the training data. It does not use class weighting (`class_weight="balanced"`).

## Dataset and Source

Jirzo's machine-learning model is trained using the publicly available **Risk-Based Authentication (RBA) Login Dataset**. It contains real-world login activity collected from a large online service in Norway.

The dataset was obtained from the following sources:

- **GitHub Repository:** https://github.com/das-group/rba-dataset
- **Zenodo Record:** https://zenodo.org/record/6782156
- **Version:** 1.0.0
- **Published:** 30 June 2022
- **Authors:** Wiefling et al.

The dataset contains approximately 31.2 million login attempts, including failed logins, known attack-IP activity, and confirmed account takeovers.

For Jirzo, I created a smaller training sample from the original dataset rather than training directly on all available records. The sample contains login histories from three groups of users:

- 138 users with confirmed account takeovers.
- 3,000 users with login activity involving attack IPs.
- 3,000 users with neither of these indicators.

This resulted in a sample of 26,341 login attempts. Each selected user's complete login history was retained to calculate behavioural features based on previous activity.

The dataset was divided into training and testing sets by user (60% training and 40% testing). This ensures that login records belonging to the same user do not appear in both sets.

The original dataset is used for model training and evaluation. Its IP addresses are not used as model inputs because the attack-IP label is itself based on IP information. Using those addresses could allow the model to learn the label directly rather than identify suspicious login behaviour.

The dataset and generated sample files are not included in the project repository. Follow the instructions in [Rebuilding the Model](#rebuilding-the-model) to prepare the training data.


### How the Model Is Used

The model works as a second opinion alongside the rule-based engine. If the rules return `allow` but the model score is 40 or higher, the decision is increased to `step_up_mfa`.

The model can only increase the security level. It cannot lower a decision made by the rules or override an account lockout.

The threshold of 40 was selected using the model's evaluation results on the held-out test users.

### Extended Model (Evaluated, Not Deployed)

I also experimented with an extended version of the model by adding two more features:

| Extra feature | Description |
|---|---|
| `is_bot` | Identifies login attempts coming from bot user agents. |
| `prior_logins` | Counts the user's previous successful logins, capped at 50. |

Unlike the deployed four-feature model, this version uses `class_weight="balanced"` during training. This gives more importance to the less frequent class and helps the model handle the imbalance in the training data.

The extended model showed better results in detecting confirmed account takeovers. However, it is not currently deployed because new accounts have no previous login history, which requires additional handling.

The results were:

| System | Flagged | Precision | Recall | F1 | Takeovers caught (of 58) |
|---|---|---|---|---|---|
| Rules alone | 9.5% | 0.31 | 0.11 | 0.16 | 22 |
| Extended model (top 5% threshold) | 13.8% | 0.35 | 0.19 | 0.25 | 25 |
| Extended model (top 10% threshold) | 16.7% | 0.35 | 0.23 | 0.28 | 25 |

The extended model uses different score thresholds because class balancing changes the model's score distribution. These thresholds were selected using training-user scores, not the test set.

For now, Jirzo continues to use the four-feature model, while the extended version remains an experimental improvement for future work.


## Project Progress

| Component | Status |
|---|---|
| Risk engine and automated tests | Completed |
| Model training and evaluation | Completed |
| PostgreSQL database schema on Neon | Completed |
| Login-event recording and database verification | Completed |
| Password login integration | In progress |
| Google sign-in integration | In progress |
| Shared audit logging service | In progress |
| New-device confirmation without 2FA | Planned |
| IP geolocation | Planned |
| VPN detection | Planned |
| Enforcing risk-engine decisions | Planned |
| Retraining with application login data | Planned |

The current focus is connecting the risk engine to both authentication methods and reviewing its decisions in shadow mode before enabling enforcement.

---

## Limitations

There are a few limitations to the current implementation:

- The model is trained on a public dataset from a single online service. Its performance on that dataset does not guarantee the same results in Jirzo.
- The training label combines attack-IP activity and confirmed account takeovers. These are not necessarily the same type of suspicious behaviour.
- The test set contains only 58 confirmed account takeovers, so takeover detection results should be interpreted carefully.
- The deployed model uses four behavioural features. Most of the current protection comes from the rule-based engine.
- Country changes, impossible travel, and VPN detection depend on IP geolocation and VPN detection services that have not yet been integrated.
- The application uses trusted-device cookies to identify new devices, while the training dataset identifies devices using browser and operating-system history.
- Login-hour detection currently uses one configured application timezone rather than an individually configured timezone for each user.

---

## Security Notes

- Passwords are stored as hashes.
- OTP values are hashed before being stored.
- Phone numbers and TOTP secrets are encrypted.
- Account lockouts, device verification, and audit logging operate independently of the machine-learning model.
- Environment variables and sensitive credentials are kept outside the repository.
- The dataset, generated sample files, and intermediate model files are not included in the repository.
