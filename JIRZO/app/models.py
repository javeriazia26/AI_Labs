from datetime import datetime, timezone

from sqlalchemy.dialects.postgresql import JSONB

from app import db


# =========================================================
# USER
# =========================================================

class User(db.Model):
    __tablename__ = "users"

    user_id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    full_name = db.Column(db.String(50), nullable=True)
    pass_hash = db.Column(db.String(255), nullable=True)      # None for Google-only accounts
    email_id = db.Column(db.String(255), unique=True, nullable=False)
    phone_hash = db.Column(db.String(255), unique=True, nullable=True)
    phone_encrypt = db.Column(db.Text, nullable=True)

    u_title = db.Column(db.String(100), nullable=True)

    picture = db.Column(db.Text, nullable=True)
    avatar_data = db.Column(db.LargeBinary)
    avatar_mime = db.Column(db.String(50))

    bio = db.Column(db.Text, nullable=True)
    u_role = db.Column(db.String(30), default="user", nullable=False)
    location = db.Column(db.String(100), nullable=True)

    verified = db.Column(db.Boolean, default=False, nullable=False)

    # lockout counters (read by the risk engine's hard rules)
    password_attempt = db.Column(db.Integer, default=0, nullable=False)
    otp_resend_count = db.Column(db.Integer, default=0, nullable=False)
    otp_lock_until = db.Column(db.DateTime, nullable=True)
    account_lock_until = db.Column(db.DateTime, nullable=True)
    
    totp_last_step = db.Column(db.Integer, nullable=True)
    totp_attempt = db.Column(db.Integer, default=0, nullable=False, server_default="0")
    
    two_factor_enabled = db.Column(db.Boolean, default=False, nullable=False)
    phone_verified = db.Column(db.Boolean, default=False, nullable=False)
    account_notifications = db.Column(db.Boolean, default=True, nullable=False)
    security_notifications = db.Column(db.Boolean, default=True, nullable=False)


    totp_secret = db.Column(db.Text, nullable=True)           # encrypt before saving

    # Relationships (auth only)
    otps = db.relationship("OTP", back_populates="user", cascade="all, delete-orphan")
    notifications = db.relationship("Notification", back_populates="user", cascade="all, delete-orphan")
    trusted_devices = db.relationship("TrustedDevice", back_populates="user", cascade="all, delete-orphan")
    oauth_identities = db.relationship("OAuthIdentity", back_populates="user", cascade="all, delete-orphan")
    login_events = db.relationship("LoginEvent", back_populates="user", cascade="all, delete-orphan")
    pending_devices = db.relationship("PendingDevice", back_populates="user", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<User {self.username}>"


# =========================================================
# TRUSTED DEVICE
# =========================================================

class TrustedDevice(db.Model):
    __tablename__ = "trusted_devices"
    # looked up on every login by (user, hashed cookie token)
    __table_args__ = (db.Index("ix_trusted_user_token", "u_id", "device_token_hash"),)

    device_id = db.Column(db.Integer, primary_key=True)
    u_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    device_token_hash = db.Column(db.String(255), nullable=False)

    device_name = db.Column(db.String(100), nullable=False, default="Unknown Device")
    created_at = db.Column(db.DateTime,  default=lambda: datetime.now(timezone.utc))
    last_used_at = db.Column(db.DateTime)

    user = db.relationship("User", back_populates="trusted_devices")


# =========================================================
# PENDING DEVICE
# =========================================================
class PendingDevice(db.Model):
    __tablename__ = "pending_devices"

    pending_id = db.Column(db.Integer, primary_key=True)
    u_id = db.Column(db.Integer, db.ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    device_token_hash = db.Column(db.String(255), nullable=False)   # hash of the cookie set at login
    confirm_token_hash = db.Column(db.String(255), nullable=False, unique=True, index=True)  # hash of the emailed token
    device_name = db.Column(db.String(100), nullable=False, default="Unknown Device")
    ip_address = db.Column(db.String(45))
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(12), nullable=False, default="pending")   # pending, confirmed, denied

    user = db.relationship("User", back_populates="pending_devices")

# =========================================================
# OAUTH IDENTITY
# =========================================================

class OAuthIdentity(db.Model):
    __tablename__ = "oauth_identities"
    __table_args__ = (
        db.UniqueConstraint("provider", "provider_user_id", name="uq_oauth_provider_user"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)

    provider = db.Column(db.String(30), nullable=False)
    provider_user_id = db.Column(db.String(255), nullable=False)
    provider_email = db.Column(db.String(255), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    user = db.relationship("User", back_populates="oauth_identities")


# =========================================================
# OTP
# =========================================================

class OTP(db.Model):
    __tablename__ = "otps"

    otp_id = db.Column(db.Integer, primary_key=True)
    u_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    ip_address = db.Column(db.String(45), nullable=False)
    otp_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    purpose = db.Column(db.String(50), nullable=False)
    otp_attempt = db.Column(db.Integer, default=0, nullable=False)

    user = db.relationship("User", back_populates="otps")

    def __repr__(self):
        return f"<OTP {self.otp_id}>"


# =========================================================
# AUDIT LOG
# =========================================================

class AuditLog(db.Model):
    __tablename__ = "audit_log"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    time = db.Column(db.Time, default=lambda: datetime.utcnow().time(), nullable=False)
    username = db.Column(db.String(50), nullable=False)
    ip_address = db.Column(db.String(45), nullable= False)
    action = db.Column(db.String(100), nullable=False)
    entity = db.Column(db.String(50), nullable=False)
    # Keep the audit row when a user is deleted, and allow events with no known user.
    u_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="SET NULL"),
        nullable=True,
    )


# =========================================================
# NOTIFICATION
# =========================================================

class Notification(db.Model):
    __tablename__ = "notifications"

    notification_id = db.Column(db.Integer, primary_key=True)
    n_title = db.Column(db.String(150), nullable=False)
    n_des = db.Column(db.Text, nullable=True)
    u_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    n_time = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    notification_type = db.Column(db.String(50), nullable=True)
    is_read = db.Column(db.Boolean, default=False, nullable=False)

    user = db.relationship("User", back_populates="notifications")

    def __repr__(self):
        return f"<Notification {self.notification_id}>"


# =========================================================
# LOGIN EVENT  (one row per login attempt, feeds the risk engine)
# =========================================================

class LoginEvent(db.Model):
    __tablename__ = "login_events"
    __table_args__ = (db.Index("ix_login_user_time", "u_id", "created_at"),)

    login_event_id = db.Column(db.Integer, primary_key=True)
    u_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False,
                       default=lambda: datetime.now(timezone.utc))

    login_method = db.Column(db.String(20), nullable=False)    # "password" or "google"
    success = db.Column(db.Boolean, nullable=False, default=False)

    ip_address = db.Column(db.String(45))
    country = db.Column(db.String(3))                           # store uppercase, e.g. "PK"
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    device_info = db.Column(db.String(255))
    browser_info = db.Column(db.String(255))
    os_info = db.Column(db.String(255))
    trusted_device_id = db.Column(
        db.Integer,
        db.ForeignKey("trusted_devices.device_id", ondelete="SET NULL"),
        nullable=True,
    )

    features = db.Column(JSONB)         # exactly what the engine received
    risk_score = db.Column(db.Integer)  # model score, empty for hard-rule lockouts
    decision = db.Column(db.String(20))
    floor_reasons = db.Column(JSONB)
    policy_action = db.Column(db.String(20))
    enforced = db.Column(db.Boolean, nullable=False, default=False)  # False in shadow mode
    outcome = db.Column(db.String(30))  # filled in later (totp_passed, user_confirmed, ...)

    user = db.relationship("User", back_populates="login_events")
    device = db.relationship("TrustedDevice")
