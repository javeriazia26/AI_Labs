
# Jirzo — Risk-Based Login Security

Jirzo is a Flask web application with a hybrid login risk engine. Every sign-in is checked using account lockout rules, rule-based risk signals and a machine-learning model. The result is recorded for review and helps determine how a login should be handled: allowed, flagged, sent for additional verification or blocked.

The engine runs in **shadow mode by default**. It evaluates and records login attempts without changing the user's normal login experience, allowing its decisions to be reviewed before enforcement.

## Features

- **Authentication:** Email and password registration, login, email verification and password reset.
- **Google OAuth:** Sign in using a Google account.
- **Two-factor authentication:** Authenticator-based TOTP verification.
- **Trusted devices:** Recognises previously trusted devices and handles unfamiliar-device verification.
- **Risk assessment:** Evaluates login behaviour using weighted rules and a machine-learning model.
- **Login history:** Records login activity, IP addresses, approximate locations, devices and risk decisions.
- **Security dashboard:** Displays account activity, login trends, trusted devices and security notifications.
- **Audit logging:** Keeps records of important authentication and security events.

## How It Works

Each login attempt passes through the authentication flow. The risk engine evaluates the login using rule-based checks and a machine-learning model.

```text
             Login Attempt
                   |
                   v
           Check Account Lock
                   |
                   v
            Verify Credentials
                   |
                   v
          Check Email Verification
                   |
                   v
          Evaluate Login Risk
                   |
          +--------+--------+
          |                 |
      Risk Rules       Decision Tree
          |                 |
          +--------+--------+
                   |
                   v
           Save Login Event
                   |
                   v
            Check Device
                   |
          +--------+--------+
          |                 |
      Known Device      New Device
                            |
                     Check 2FA Status
                            |
                 +----------+----------+
                 |                     |
               2FA On                2FA Off
                 |                     |
          Email Verification      Email Review Link
```

The engine records the evaluated signals, risk score and resulting decision. In shadow mode, these decisions are stored for review but do not enforce a different login outcome.

## Risk Assessment Engine

The risk engine is located in `app/risk_engine/`. Its logic is separated from Flask routes and database operations so that individual components can be tested independently.

### Risk Signals

The rule-based engine assigns points to different login signals.

| Signal | Points |
|---|---:|
| New device | 25 |
| New country | 20 |
| Impossible travel | 30 |
| Unusual login hour | 10 |
| Failed attempts | 7 each |
| OTP requests | 5 each |
| VPN detected | 12 |

The risk score is capped at 100.

### Risk Decisions

| Score | Decision |
|---|---|
| Below 30 | `allow` |
| 30–59 | `step_up_mfa` |
| 60–79 | `review` |
| 80–100 | `block` |

Some conditions can trigger a minimum risk decision regardless of the calculated score. These include impossible travel, a previously unseen country and certain combinations of VPN activity, failed logins and OTP requests.

### Lockouts and Policy

Lockout checks are handled before model evaluation.

- Five consecutive failed passwords result in a one-day account lock.
- Reaching the configured one-time-code request limit locks further verification requests.

The policy considers the risk decision and whether the account has 2FA enabled. Depending on the result, it can allow a login, require TOTP, send an alert, suggest enabling 2FA or deny access.

### Operating Modes

| Mode | Behaviour |
|---|---|
| `shadow` | Evaluates and records login attempts without enforcing risk decisions. |
| `enforce` | Applies the action selected by the risk policy. |
| `off` | Disables risk scoring and event recording. |

The default mode is `shadow`.

## Machine Learning

Jirzo uses a **scikit-learn Decision Tree Classifier** as an additional component of its hybrid risk engine.

The model acts as an escalation layer. It does not lower a decision already made by the rules or override lockouts and minimum decision rules.

### Model Features

The deployed model uses four behavioural features calculated from a user's earlier login activity.

| Feature | Description |
|---|---|
| `new_device` | Whether the browser and operating-system combination has appeared in an earlier successful login. |
| `new_country` | Whether the country has appeared in an earlier successful login. |
| `unusual_hour` | Whether the login occurs before 06:00 or from 23:00 onwards. |
| `failed_attempts` | Consecutive failed logins since the previous successful login. |

### Model Configuration

```python
DecisionTreeClassifier(
    max_depth=5,
    min_samples_leaf=50,
    random_state=42
)
```

Rows with five or more failed attempts are excluded from training because the account lockout rule handles those cases before the model is reached.

### Evaluation

The model was evaluated using a **user-based train/test split**. Records belonging to the same user were kept on one side of the split to avoid having that user's login history in both training and testing data.

| Evaluation Detail | Value |
|---|---:|
| Sampled users | 6,138 |
| Login records in sample | 26,341 |
| Training split | 60% |
| Test split | 40% |
| Test login records | 10,240 |
| Confirmed takeovers in test set | 58 |

The following table compares the evaluated systems.

| System | Flagged | Accuracy | Precision | Recall | F1 | Takeovers caught |
|---|---:|---:|---:|---:|---:|---:|
| Lockout rules only | 3.0% | — | 0.36 | 0.04 | — | 0/58 |
| Rules alone | 9.5% | 70.5% | 0.31 | 0.11 | 0.16 | 22/58 |
| Hybrid: rules + model | — | **69.5%** | **0.33** | **0.17** | **0.23** | **22/58** |

The hybrid system improves recall and F1 against the dataset's suspicious-login label. Both the rules-only and hybrid systems caught 22 of the 58 confirmed takeovers in this test set.

Additional experiments compared models using more login-history features. These experiments helped guide the design, but the extended model is not the one currently deployed.

## Dataset

The model was developed using the public **Risk-Based Authentication (RBA) dataset**.

- [RBA dataset on Zenodo](https://zenodo.org/record/6782156)
- [RBA dataset on GitHub](https://github.com/das-group/rba-dataset)
- Dataset authors: Wiefling et al.

The dataset contains login activity, login outcomes, country information, browser and operating-system details, and labels for attack-IP activity and confirmed account takeovers.

The sample used for the model contains 26,341 login records from selected users. The training scripts build this sample from the original dataset.

Raw IP addresses are not used as model features. The attack-IP label is based on IP information, so using the address could allow the model to memorise information behind the label instead of learning login behaviour.

## IP and Location Information

The application records client IP addresses with login events and audit entries. It uses the local **MaxMind GeoLite2 City** database to look up approximate countries and coordinates.

This information supports new-country detection, impossible-travel checks and the login history shown to users.

IP-based locations are approximate. VPNs, mobile networks and relays may resolve to their exit point rather than the user's actual location. Timestamps are stored in UTC and displayed using the configured application time zone.

## Security Dashboard

The signed-in dashboard gives users an overview of their account activity, including:

- Current risk level and most recent login score.
- Login activity and risk trends.
- Flagged login attempts.
- Trusted devices and recently used IP addresses.
- Login locations, devices and decisions.
- Security notifications and account verification status.

## Tech Stack

| Area | Technology |
|---|---|
| Backend | Python, Flask |
| Database | PostgreSQL (Neon) |
| ORM and migrations | SQLAlchemy, Flask-Migrate |
| Machine learning | scikit-learn |
| Authentication | Flask authentication flow, Google OAuth |
| Two-factor authentication | TOTP |
| Geolocation | MaxMind GeoLite2 City |
| Frontend | HTML, CSS, JavaScript, Jinja2 |
| Testing | pytest |

## Project Structure

```text
run.py
app/
├── __init__.py
├── models.py
├── routes/
│   ├── auth/
│   └── user/
├── services/
│   ├── login_flow.py
│   ├── device_service.py
│   ├── geo_service.py
│   ├── audit.py
│   ├── otp_service.py
│   ├── email_service.py
│   ├── encryption_service.py
│   └── authenticator_service.py
└── risk_engine/
    ├── rules.py
    ├── features.py
    ├── model.py
    ├── policy.py
    ├── engine.py
    ├── model.joblib
    └── tests/
templates/
static/
migrations/
build_sample.py
train_rba.py
evaluate_rba.py
train_compare.py
```

## Getting Started

### Requirements

- Python 3.12
- PostgreSQL database
- SMTP account
- Google OAuth credentials
- MaxMind GeoLite2 City database

### 1. Clone the Repository

```bash
git clone <your-repository-url>
cd Jirzo
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate it on Windows:

```bash
.venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root.

```env
SECRET_KEY=
DATABASE_URL=

HASH_KEY=
ENCRYPTION_KEY=

MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USERNAME=
MAIL_PASSWORD=

GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=

APP_TIMEZONE=Asia/Karachi
RISK_MODE=shadow
GEOIP_DB_PATH=GeoLite2-City.mmdb
```

Use a Gmail app password for `MAIL_PASSWORD`.

Download the GeoLite2 City database separately and set `GEOIP_DB_PATH` to its location. Install `tzdata` on Windows if required for time-zone support.

### 5. Apply Database Migrations

```bash
flask db upgrade
```

### 6. Run the Application

```bash
python run.py
```

For Google sign-in, add the following callback URL to the authorised redirect URIs in your Google OAuth client:

```text
<your-domain>/login/google/callback
```

## Training the Model

To rebuild the training sample and model, run:

```bash
python build_sample.py
python train_rba.py
python evaluate_rba.py
```

The sample-building script reads the downloaded RBA dataset and creates `rba_sample_features.csv`. The training script saves the newly trained model as `model_new.joblib`.

To use the new model, copy it to:

```text
app/risk_engine/model.joblib
```

Keep the scikit-learn version consistent between training and application environments. The dataset archive, generated sample and intermediate model files are not included in the repository.

## Tests

Run the risk-engine tests using:

```bash
python -m pytest app/risk_engine/tests -v
```

The tests cover lockouts, risk rules, feature generation, policy decisions and engine behaviour, including the rule that a locked login must not reach the model.

## Future Improvements

- Review shadow-mode results before enabling enforcement.
- Add backup codes for authenticator-based 2FA.
- Add rate limiting by IP address.
- Support approval of new devices from an already trusted device.
- Move email processing to background jobs.
- Explore retraining with login data collected by the application.

## Security

Keep credentials and private data out of version control. Do not commit:

- `.env` files
- OAuth secrets
- Database credentials
- The RBA dataset archive
- Generated training files
- The GeoLite2 database
