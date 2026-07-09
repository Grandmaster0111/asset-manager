from functools import wraps
from flask import session, redirect, url_for, request, make_response
from werkzeug.security import check_password_hash
from app.models import User

def check_auth(username, password):
    """Verify username and password via Database Models."""
    user = User.query.filter_by(username=username).first()
    if user and check_password_hash(user.password_hash, password):
        # We inject is_admin into the session temporarily on validation
        session['is_admin'] = user.is_admin
        return True
    return False

def require_auth(f):
    """Decorator to require session authentication on routes."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user' not in session:
            if request.headers.get('HX-Request'):
                res = make_response()
                res.headers['HX-Redirect'] = url_for('main.login')
                return res
            return redirect(url_for('main.login'))
        return f(*args, **kwargs)
    return decorated_function
