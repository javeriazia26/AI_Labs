from flask import redirect, url_for, flash, session, current_app
from app import db
from app.models import User



def user_required():

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for('auth.login'))
    
    user = User.query.filter_by(user_id=session['user_id']).first()
    
    if user.u_role != "user":
        flash("Access denied!", "error")
        return redirect(url_for('dash.user_dash'))
    
    return None

