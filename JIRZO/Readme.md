Jirzo --- Risk-Based Login Security
Jirzo is a Flask application that adds a risk assessment layer to the login process. Instead of checking only whether a password is correct, it looks at signals such as unfamiliar devices, new login countries, unusual login times and repeated failed attempts.
The project combines rule-based detection with a machine-learning model. Together, these components assess each login and produce a decision such as allow, request additional verification, flag for review or block.
Jirzo also includes account security features such as email verification, Google sign-in, authenticator-based two-factor authentication and trusted-device management.
Current default: The risk engine runs in shadow mode. It records and evaluates login attempts without enforcing its risk decisions.
Features
Authentication: Email/password registration and login, email verification, password reset and Google OAuth.
Two-factor authentication: TOTP authenticator setup using a QR code, with verification before enabling 2FA.
Device recognition: Trusted-device cookies and email-based review for unfamiliar devices.
Risk assessment: Lockout rules, risk signals, weighted scoring and a decision-tree model.
Login monitoring: Login history with IP address, approximate location, device and risk information.
Security dashboard: Risk trends, recent login activity, trusted devices and security notifications.
Account activity: Audit logging for important authentication and security events.
How It Works
Each login attempt passes through the authentication flow and, when applicable, the risk assessment engine.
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
The risk engine records the features it evaluated, the resulting decision and the action selected by the policy. In shadow mode, the decision is recorded but does not change the normal login experience.
Risk Assessment Engine
The risk engine lives in app/risk_engine/ and is kept separate from Flask routes and database operations. This makes its decision logic easier to test independently.
Risk signals
The rule-based engine uses several signals:
Signal                 Points
New device                 25 New country                20 Impossible travel          30 Unusual login hour         10 Failed attempts        7 each OTP requests           5 each VPN detected               12
The score is capped at 100.
Score      Decision
Below 30   allow 30--59     step_up_mfa 60--79     review 80--100    block
Some conditions also have minimum decisions, regardless of the weighted score. These include impossible travel, a previously unseen country and a combination of VPN activity, a failed login and an OTP request.
Lockouts and policy
Lockouts are handled before model evaluation:
Five consecutive failed passwords result in a one-day account lock.
Reaching the configured one-time-code request limit locks further verification requests.
The policy then considers both the risk decision and whether the account has 2FA enabled. Depending on the result, it can allow the login, require TOTP, send an alert, suggest enabling 2FA or deny access.
Operating modes
Mode                               Behaviour
shadow                           Scores and records login attempts without enforcing risk decisions.
enforce                          Applies the action selected by the risk policy.
off                              Disables risk scoring and event recording.
The default mode is shadow.
Machine Learning
Jirzo uses a scikit-learn Decision Tree Classifier as a second opinion within the hybrid risk engine. It is an escalation layer; it does not lower a decision already made by the rules or override lockouts and floor rules.
The deployed model uses four behavioural features, calculated from a user's earlier login activity:
Feature                            Meaning
new_device                       Browser and operating-system combination has not appeared in an earlier successful login.
new_country                      Country has not appeared in an earlier successful login.
unusual_hour                     Login occurs before 06:00 or from 23:00 onwards.
failed_attempts                  Consecutive failed logins since the previous successful login.
The model configuration is:
DecisionTreeClassifier(
    max_depth=5,
    min_samples_leaf=50,
    random_state=42
)
Rows with five or more failed attempts are excluded from training because the lockout rule handles those cases before the model is reached.
Evaluation
The model was evaluated using a user-based train/test split. A user's records were kept on one side of the split to avoid having the same user's login history in both training and testing data.
Evaluation detail                    Value
Sampled users                        6,138 Login records in sample             26,341 Training split                         60% Test split                             40% Test login records                  10,240 Confirmed takeovers in test set         58
The test comparison:
System        Flagged    Accuracy   Precision     Recall         F1   Takeovers caught
Lockout          3.0%         ---        0.36       0.04        ---        0/58 rules only
Rules alone      9.5%       70.5%        0.31       0.11       0.16       22/58
Hybrid:         ---   69.5%    0.33   0.17   0.23   22/58 rules +
model
The hybrid system improves recall and F1 against the dataset's suspicious-login label. The rules and hybrid system both caught 22 of the 58 confirmed takeovers in this test set.
Additional experiments compared models with more login-history features. These experiments helped guide the design, but the extended model is not the one currently deployed.
Dataset
The model was developed using the public Risk-Based Authentication (RBA) dataset.
RBA dataset on Zenodo
RBA dataset on GitHub
Authors: Wiefling et al.
The dataset contains login activity, login outcomes, country information, browser and operating-system details, and labels for attack-IP activity and confirmed account takeovers.
The sample used for the model contains 26,341 login records from selected users. The training scripts build this sample from the original dataset.
The raw IP address is deliberately not used as a model feature. The attack-IP label is itself based on IP information, so using the address could allow the model to memorise the information behind the label instead of learning login behaviour.
IP and Location Information
The application records the client IP address with login events and audit entries. It uses the local MaxMind GeoLite2 City database to look up an approximate country and coordinates.
This information supports new-country detection, impossible-travel checks and the login history shown to users.
IP-based locations are approximate. VPNs, mobile networks and relays may resolve to their exit point rather than the user's actual location. All timestamps are stored in UTC and displayed using the configured application time zone.
Security Dashboard
The signed-in dashboard gives users an overview of account activity, including:
Current risk level and most recent login score.
Login activity and risk trends.
Flagged login attempts.
Trusted devices and recently used IP addresses.
Login locations, devices and decisions.
Security notifications and account verification status.
Screenshots
Add screenshots of the main parts of the application here, such as the login page, security dashboard, login history, device management and 2FA settings.
Tech Stack
Area                        Technology
Backend                     Python, Flask Database                    PostgreSQL (Neon) ORM and migrations          SQLAlchemy, Flask-Migrate Machine learning            scikit-learn Authentication              Flask authentication flow, Google OAuth Two-factor authentication   TOTP Geolocation                 MaxMind GeoLite2 City Frontend                    HTML, CSS, JavaScript, Jinja2 Testing                     pytest
Project Structure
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
Getting Started
Requirements
Python 3.12
PostgreSQL database
SMTP account
Google OAuth credentials
MaxMind GeoLite2 City database
1. Clone the repository
git clone <your-repository-url>
cd Jirzo
2. Create and activate a virtual environment
python -m venv .venv
Windows:
.venv\Scripts\activate
3. Install dependencies
pip install -r requirements.txt
4. Configure environment variables
Create a .env file in the project root:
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
Use a Gmail app password for MAIL_PASSWORD. Install tzdata on Windows if required for time-zone support.
Download the GeoLite2 City database separately and set GEOIP_DB_PATH to its location.
5. Apply database migrations
flask db upgrade
6. Run the application
python run.py
For Google sign-in, add the following callback URL to the authorised redirect URIs in your Google OAuth client:
<your-domain>/login/google/callback
Training the Model
To rebuild the training sample and model:
python build_sample.py
python train_rba.py
python evaluate_rba.py
The sample-building script reads the downloaded RBA dataset and creates rba_sample_features.csv. The training script saves the newly trained model as model_new.joblib.
To use the new model, copy it to:
app/risk_engine/model.joblib
Keep the scikit-learn version consistent between training and application environments. The dataset archive, generated sample and intermediate model files are not included in the repository.
Tests
Run the risk-engine tests with:
python -m pytest app/risk_engine/tests -v
The tests cover lockouts, risk rules, feature generation, policy decisions and engine behaviour, including the rule that a locked login must not reach the model.
Future Improvements
Review shadow-mode results before enabling enforcement.
Add VPN detection.
Add backup codes for authenticator-based 2FA.
Add rate limiting by IP address.
Support approval of new devices from an already trusted device.
Move email processing to background jobs.
Explore retraining with login data collected by the application.
Security
Keep credentials and private data out of version control. Do not commit .env, OAuth secrets, database credentials, the RBA dataset archive, generated training files or the GeoLite2 database.
Jirzo brings together authentication, device recognition, rule-based checks and machine learning to explore a more context-aware approach to login security.
