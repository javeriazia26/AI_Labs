from app.services.email_service import send_device_verification_email, send_verification_email, send_reset_password_email
import secrets, hmac, hashlib
from datetime import datetime, timedelta
from flask import current_app
from app.models import User, OTP
from app import db
from app.services.request_info import client_ip


OTP_EMAILS = {
    "email-verification": send_verification_email,
    "password-reset": send_reset_password_email,
    "device-verification": send_device_verification_email,
}
SUCCESS, INFO, ERROR = "success", "info", "error"



def generate_otp():
    return str(secrets.randbelow(900000) + 100000)

def hash_otp(otp, user_id, purpose):
    key = current_app.config["HASH_KEY"].encode()
    message = f"{user_id}:{purpose}:{otp}".encode()
    return hmac.new(key, message, hashlib.sha256).hexdigest()

def create_otp(user_id, purpose):
    
    if purpose not in OTP_EMAILS:
        return None
    
    otp = generate_otp()
    hashed_otp = hash_otp(otp, user_id, purpose)
    expires_at = datetime.utcnow() + timedelta(minutes=5)
    ip_address=client_ip()
    
    email_otp = OTP(
        u_id=user_id,
        otp_hash=hashed_otp,
        ip_address=ip_address,
        expires_at=expires_at,
        purpose=purpose
    )

    existing = OTP.query.filter_by(u_id=user_id, purpose=purpose).first()

    try:
        if existing:
            db.session.delete(existing)

        db.session.add(email_otp)
        db.session.commit()

        saved = OTP.query.filter_by(u_id=user_id, purpose=purpose).first()
        return otp

    except Exception as e:
        current_app.logger.exception("OTP creation failed")
        db.session.rollback()
        return None
    
def verify_otp(user_id, otp, purpose):
    
    record = OTP.query.filter_by(u_id=user_id, purpose=purpose).first()
    
    if record is None:
        return "OTP not found", "error"
        
    if record.expires_at < datetime.utcnow():

        db.session.delete(record)
        db.session.commit()
        return "OTP has expired. Please request a new OTP.", "error"
        
    if record.otp_attempt >= 5:
        db.session.delete(record)
        db.session.commit()
        return "Maximum attempts reached. Please request a new OTP.", "error"
    
    # Check if the provided OTP matches the hashed OTP in the database
    if not hmac.compare_digest(hash_otp(otp, user_id, purpose), record.otp_hash):
        record.otp_attempt += 1

        if record.otp_attempt >= 5:
            db.session.delete(record)
            db.session.commit()
            return "Maximum attempts reached. Please request a new OTP.", "error"

        db.session.commit()
        return f"Invalid OTP. You have {5 - record.otp_attempt} attempts left.", "error"

    # Correct OTP
    db.session.delete(record)
    db.session.commit()

    return "OTP verified successfully.", "success"
    
    
def send_resend_otp(user_id, purpose):
    user = db.session.get(User, user_id)
    if not user:
        return "User not found.", "error"

    now = datetime.utcnow()
    
    sender = OTP_EMAILS.get(purpose)
    if sender is None:
        return "Unknown request.", ERROR
    
    # Resend limit window is still active
    if user.otp_lock_until and now < user.otp_lock_until:
        if user.otp_resend_count >= 3:
            return "You have already reached the maximum resend limit for today.", "error"

    record = OTP.query.filter_by(u_id=user_id, purpose=purpose).first()

    # OTP already exists and is still valid
    if record and record.expires_at > datetime.utcnow():
        return "You already have a valid OTP. Please check your email.", "info"

    # No OTP exists or the existing OTP has expired
    otp = create_otp(user_id, purpose=purpose)

    if otp is None:
        return "Unable to create OTP. Please try again later.", "error"

    message, category = sender(user.email_id, otp)
    print("SENDER:", sender, sender.__module__)


    if category == "error":
        # Delete the OTP because the email wasn't sent
        record = OTP.query.filter_by(u_id=user_id, purpose=purpose).first()
        if record:
            db.session.delete(record)
            db.session.commit()

        return message, category

    # Update resend count
    if user.otp_lock_until and now < user.otp_lock_until:
        user.otp_resend_count += 1
    else:
        user.otp_resend_count = 1
        user.otp_lock_until = now + timedelta(days=1)

    db.session.commit()

    return "A new OTP has been sent to your email.", "success"
