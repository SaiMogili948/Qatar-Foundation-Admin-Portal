import os
from datetime import timedelta

basedir = os.path.abspath(os.path.dirname(__file__))


class Config:
    # Secret key for session signing — override via environment variable in production
    SECRET_KEY = os.environ.get('SECRET_KEY', 'qatar-foundation-admin-secret-key-2024')

    # SQLite database stored in the project root
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        'sqlite:///' + os.path.join(basedir, 'admin_portal.db')
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Session lifetime when "Remember Me" is NOT checked → ends when browser closes
    # When checked, we set session.permanent = True and use this duration
    PERMANENT_SESSION_LIFETIME = timedelta(days=30)

    # Password-reset token validity period (US-1.3)
    RESET_TOKEN_MAX_AGE = 3600  # 1 hour in seconds

    # Allowed opportunity categories (US-2.2)
    ALLOWED_CATEGORIES = [
        'Technology',
        'Business',
        'Design',
        'Marketing',
        'Data Science',
        'Other',
    ]
