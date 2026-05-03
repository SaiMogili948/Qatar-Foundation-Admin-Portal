"""
routes.py — All Flask API endpoints for the Qatar Foundation Admin Portal.

Task 1 – Authentication  (Day 1)
    POST /api/signup              US-1.1  Admin Sign Up
    POST /api/login               US-1.2  Admin Login
    POST /api/logout              US-1.2  Admin Logout
    POST /api/forgot-password     US-1.3  Forgot Password
    GET  /api/reset-password/<token>   US-1.3  Validate reset token
    POST /api/reset-password/<token>   US-1.3  Apply new password

Task 2 – Opportunity Management  (Day 2)
    GET    /api/opportunities            US-2.1  View all (own) opportunities
    POST   /api/opportunities            US-2.2  Create new opportunity
    GET    /api/opportunities/<id>       US-2.4  View single opportunity details
    PUT    /api/opportunities/<id>       US-2.5  Edit an opportunity
    DELETE /api/opportunities/<id>       US-2.6  Delete an opportunity

Utility
    GET  /                        Serve the main admin.html page
"""

import re
import logging
from functools import wraps

from flask import (
    Blueprint,
    request,
    jsonify,
    session,
    send_from_directory,
    current_app,
)
from flask_login import (
    login_user,
    logout_user,
    login_required,
    current_user,
)
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature

from models import db, Admin, Opportunity
from config import Config

logger = logging.getLogger(__name__)

bp = Blueprint('api', __name__)

# ------------------------------------------------------------------ #
# Helper utilities                                                     #
# ------------------------------------------------------------------ #

EMAIL_RE = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')


def valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match(email))


def get_serializer() -> URLSafeTimedSerializer:
    """Return a configured token serializer (used for password-reset links)."""
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'])


def _json_error(message: str, status: int = 400) -> tuple:
    return jsonify({'status': 'error', 'message': message}), status


def _json_ok(data: dict | None = None, message: str = 'success') -> tuple:
    payload = {'status': 'success', 'message': message}
    if data is not None:
        payload['data'] = data
    return jsonify(payload), 200


# ------------------------------------------------------------------ #
# Static file serving – serve sky/admin.html at root                  #
# ------------------------------------------------------------------ #

@bp.route('/')
def index():
    """Serve the main admin portal HTML page."""
    return send_from_directory('sky', 'admin.html')


@bp.route('/admin.css')
def serve_css():
    return send_from_directory('sky', 'admin.css')


@bp.route('/admin.js')
def serve_js():
    return send_from_directory('sky', 'admin.js')


# ------------------------------------------------------------------ #
# US-1.1 — Admin Sign Up                                              #
# ------------------------------------------------------------------ #

@bp.route('/api/signup', methods=['POST'])
def signup():
    """
    Accept JSON body:
        { "full_name": str, "email": str, "password": str, "confirm_password": str }

    Validations (from US-1.1):
    • All fields must be present.
    • Email must be a valid format.
    • Password must be >= 8 characters.
    • Password and confirm_password must match.
    • Email must not already be registered.

    On success → save hashed password, return 201.
    """
    data = request.get_json(silent=True) or {}

    full_name = (data.get('full_name') or '').strip()
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    confirm_password = data.get('confirm_password') or ''

    # --- Field presence ---
    if not full_name:
        return _json_error('Full name is required.')
    if not email:
        return _json_error('Email address is required.')
    if not password:
        return _json_error('Password is required.')
    if not confirm_password:
        return _json_error('Please confirm your password.')

    # --- Email format ---
    if not valid_email(email):
        return _json_error('Please enter a valid email address.')

    # --- Password length (US-1.1: at least 8 characters) ---
    if len(password) < 8:
        return _json_error('Password must be at least 8 characters long.')

    # --- Password match ---
    if password != confirm_password:
        return _json_error('Passwords do not match.')

    # --- Duplicate email check (US-1.1) ---
    if Admin.query.filter_by(email=email).first():
        return _json_error('An account with this email already exists.', 409)

    # --- Create and persist admin ---
    admin = Admin(full_name=full_name, email=email)
    admin.set_password(password)   # ← hash is stored, never plain text
    db.session.add(admin)
    db.session.commit()

    logger.info('New admin registered: %s', email)
    return jsonify({'status': 'success', 'message': 'Account created successfully. Please log in.'}), 201


# ------------------------------------------------------------------ #
# US-1.2 — Admin Login                                                #
# ------------------------------------------------------------------ #

@bp.route('/api/login', methods=['POST'])
def login():
    """
    Accept JSON body:
        { "email": str, "password": str, "remember_me": bool }

    • Wrong credentials → generic 'Invalid email or password' (do NOT reveal which field).
    • remember_me=true → session.permanent = True (cookie survives browser close).
    • On success → return admin info.
    """
    data = request.get_json(silent=True) or {}

    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    remember_me = bool(data.get('remember_me', False))

    if not email or not password:
        return _json_error('Invalid email or password.', 401)

    admin = Admin.query.filter_by(email=email).first()

    # Use constant-time comparison via check_password; generic error on failure (US-1.2)
    if not admin or not admin.check_password(password):
        return _json_error('Invalid email or password.', 401)

    # Flask-Login: log the user in
    login_user(admin, remember=remember_me)

    # If Remember Me is checked, mark session as permanent so cookie persists (US-1.2)
    if remember_me:
        session.permanent = True
    else:
        session.permanent = False

    logger.info('Admin logged in: %s (remember_me=%s)', email, remember_me)

    return _json_ok(
        data={'admin_id': admin.id, 'full_name': admin.full_name, 'email': admin.email},
        message='Login successful.',
    )


# ------------------------------------------------------------------ #
# US-1.2 — Admin Logout                                               #
# ------------------------------------------------------------------ #

@bp.route('/api/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    return _json_ok(message='Signed out successfully.')


# ------------------------------------------------------------------ #
# US-1.3 — Forgot Password                                            #
# ------------------------------------------------------------------ #

@bp.route('/api/forgot-password', methods=['POST'])
def forgot_password():
    """
    Accept JSON body: { "email": str }

    Always returns the SAME success message regardless of whether the email
    exists (prevents email enumeration — US-1.3).

    If the email IS registered, generate a signed, time-limited reset token
    and log the reset URL to the console (no actual email is sent — US-1.3).
    Token expires after 1 hour.
    """
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()

    # Always show success (US-1.3 — privacy protection)
    GENERIC_MSG = 'If that email is registered, a password reset link has been sent.'

    if not email or not valid_email(email):
        # Still return generic success — don't leak whether email exists
        return _json_ok(message=GENERIC_MSG)

    admin = Admin.query.filter_by(email=email).first()
    if admin:
        s = get_serializer()
        # Token payload is the admin's email; max_age enforced on loads()
        token = s.dumps(email, salt='password-reset-salt')
        reset_url = f'http://localhost:5000/api/reset-password/{token}'
        # Log to console instead of sending email (US-1.3)
        logger.info('PASSWORD RESET LINK for %s: %s', email, reset_url)
        print(f'\n[RESET LINK] {email} → {reset_url}\n')

    return _json_ok(message=GENERIC_MSG)


# ------------------------------------------------------------------ #
# US-1.3 — Reset Password (validate token + apply new password)       #
# ------------------------------------------------------------------ #

@bp.route('/api/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token: str):
    """
    GET  → Validate the token; return 200 if valid, 400 if expired/invalid.
    POST → Accept { "password": str, "confirm_password": str }; update password.

    Token expires after RESET_TOKEN_MAX_AGE seconds (1 hour — US-1.3).
    """
    s = get_serializer()
    try:
        email = s.loads(
            token,
            salt='password-reset-salt',
            max_age=Config.RESET_TOKEN_MAX_AGE,
        )
    except SignatureExpired:
        return _json_error('This password reset link has expired. Please request a new one.', 400)
    except BadSignature:
        return _json_error('Invalid or tampered reset link.', 400)

    if request.method == 'GET':
        return _json_ok(message='Token is valid.', data={'email': email})

    # POST — apply the new password
    data = request.get_json(silent=True) or {}
    password = data.get('password') or ''
    confirm_password = data.get('confirm_password') or ''

    if not password or len(password) < 8:
        return _json_error('Password must be at least 8 characters long.')
    if password != confirm_password:
        return _json_error('Passwords do not match.')

    admin = Admin.query.filter_by(email=email).first()
    if not admin:
        return _json_error('Admin account not found.', 404)

    admin.set_password(password)
    db.session.commit()
    logger.info('Password reset completed for: %s', email)
    return _json_ok(message='Password updated successfully. Please log in.')


# ------------------------------------------------------------------ #
# US-2.1 — View All Opportunities (GET /api/opportunities)            #
# ------------------------------------------------------------------ #

@bp.route('/api/opportunities', methods=['GET'])
@login_required
def get_opportunities():
    """
    Return all opportunities created by the currently logged-in admin.
    Other admins' opportunities are NEVER returned (US-2.3).
    """
    opps = Opportunity.query.filter_by(admin_id=current_user.id).order_by(
        Opportunity.created_at.desc()
    ).all()

    return _json_ok(data=[opp.to_dict() for opp in opps])


# ------------------------------------------------------------------ #
# US-2.2 — Add a New Opportunity (POST /api/opportunities)            #
# ------------------------------------------------------------------ #

@bp.route('/api/opportunities', methods=['POST'])
@login_required
def create_opportunity():
    """
    Accept JSON body with all required opportunity fields.
    Required: name, duration, start_date, description, skills, category, future_opportunities
    Optional: max_applicants

    On success → save and return the newly created opportunity as JSON (US-2.2).
    """
    data = request.get_json(silent=True) or {}

    # --- Required fields ---
    required_fields = ['name', 'duration', 'start_date', 'description', 'skills', 'category', 'future_opportunities']
    for field in required_fields:
        if not (data.get(field) or '').strip():
            return _json_error(f'"{field}" is required.', 400)

    name = data['name'].strip()
    duration = data['duration'].strip()
    start_date = data['start_date'].strip()
    description = data['description'].strip()
    skills_raw = data['skills'].strip()
    category = data['category'].strip()
    future_opportunities = data['future_opportunities'].strip()

    # Optional
    max_applicants_raw = data.get('max_applicants')
    max_applicants = None
    if max_applicants_raw not in (None, '', 0):
        try:
            max_applicants = int(max_applicants_raw)
            if max_applicants <= 0:
                return _json_error('max_applicants must be a positive integer.')
        except (ValueError, TypeError):
            return _json_error('max_applicants must be a valid integer.')

    # --- Category validation (US-2.2) ---
    if category not in Config.ALLOWED_CATEGORIES:
        return _json_error(
            f'Invalid category. Allowed: {", ".join(Config.ALLOWED_CATEGORIES)}'
        )

    opp = Opportunity(
        name=name,
        duration=duration,
        start_date=start_date,
        description=description,
        skills=skills_raw,          # stored as comma-separated; split on read
        category=category,
        future_opportunities=future_opportunities,
        max_applicants=max_applicants,
        admin_id=current_user.id,   # link to logged-in admin (US-2.2, US-2.3)
    )
    db.session.add(opp)
    db.session.commit()

    logger.info('Opportunity created (id=%d) by admin %d', opp.id, current_user.id)
    return jsonify({'status': 'success', 'message': 'Opportunity created.', 'data': opp.to_dict()}), 201


# ------------------------------------------------------------------ #
# US-2.4 — View Opportunity Details (GET /api/opportunities/<id>)     #
# ------------------------------------------------------------------ #

@bp.route('/api/opportunities/<int:opp_id>', methods=['GET'])
@login_required
def get_opportunity(opp_id: int):
    """
    Return full details of a single opportunity.
    Only the admin who created it can view it (US-2.4, US-2.3).
    """
    opp = Opportunity.query.filter_by(id=opp_id, admin_id=current_user.id).first()
    if not opp:
        return _json_error('Opportunity not found or access denied.', 404)

    return _json_ok(data=opp.to_dict())


# ------------------------------------------------------------------ #
# US-2.5 — Edit an Opportunity (PUT /api/opportunities/<id>)          #
# ------------------------------------------------------------------ #

@bp.route('/api/opportunities/<int:opp_id>', methods=['PUT'])
@login_required
def update_opportunity(opp_id: int):
    """
    Update an existing opportunity.
    Only the owning admin can edit it (US-2.5).
    Same validation rules apply as creation (US-2.5).
    """
    opp = Opportunity.query.filter_by(id=opp_id, admin_id=current_user.id).first()
    if not opp:
        return _json_error('Opportunity not found or access denied.', 404)

    data = request.get_json(silent=True) or {}

    # --- Required fields ---
    required_fields = ['name', 'duration', 'start_date', 'description', 'skills', 'category', 'future_opportunities']
    for field in required_fields:
        if not (data.get(field) or '').strip():
            return _json_error(f'"{field}" is required.', 400)

    category = data['category'].strip()
    if category not in Config.ALLOWED_CATEGORIES:
        return _json_error(f'Invalid category. Allowed: {", ".join(Config.ALLOWED_CATEGORIES)}')

    max_applicants_raw = data.get('max_applicants')
    max_applicants = opp.max_applicants  # keep existing value by default
    if max_applicants_raw not in (None, ''):
        try:
            max_applicants = int(max_applicants_raw) if max_applicants_raw else None
            if max_applicants is not None and max_applicants <= 0:
                return _json_error('max_applicants must be a positive integer.')
        except (ValueError, TypeError):
            return _json_error('max_applicants must be a valid integer.')
    else:
        max_applicants = None

    # Apply updates
    opp.name = data['name'].strip()
    opp.duration = data['duration'].strip()
    opp.start_date = data['start_date'].strip()
    opp.description = data['description'].strip()
    opp.skills = data['skills'].strip()
    opp.category = category
    opp.future_opportunities = data['future_opportunities'].strip()
    opp.max_applicants = max_applicants

    db.session.commit()
    logger.info('Opportunity updated (id=%d) by admin %d', opp.id, current_user.id)
    return _json_ok(data=opp.to_dict(), message='Opportunity updated successfully.')


# ------------------------------------------------------------------ #
# US-2.6 — Delete an Opportunity (DELETE /api/opportunities/<id>)     #
# ------------------------------------------------------------------ #

@bp.route('/api/opportunities/<int:opp_id>', methods=['DELETE'])
@login_required
def delete_opportunity(opp_id: int):
    """
    Permanently delete an opportunity.
    Only the admin who created it can delete it (US-2.6).
    """
    opp = Opportunity.query.filter_by(id=opp_id, admin_id=current_user.id).first()
    if not opp:
        return _json_error('Opportunity not found or access denied.', 404)

    db.session.delete(opp)
    db.session.commit()
    logger.info('Opportunity deleted (id=%d) by admin %d', opp_id, current_user.id)
    return _json_ok(message='Opportunity deleted successfully.')


# ------------------------------------------------------------------ #
# Auth guard for unauthorised API requests                             #
# ------------------------------------------------------------------ #

@bp.app_errorhandler(401)
def unauthorised(e):
    """Return JSON 401 instead of an HTML redirect for API calls."""
    return jsonify({'status': 'error', 'message': 'Authentication required. Please log in.'}), 401
