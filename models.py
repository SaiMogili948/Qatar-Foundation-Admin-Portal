"""
Database models for the Qatar Foundation Admin Portal.

Admin  – stores admin credentials (password hashed with Werkzeug)
Opportunity – stores opportunities created by an admin (linked via Foreign Key)
"""

from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

db = SQLAlchemy()


class Admin(UserMixin, db.Model):
    """
    Represents an admin account.

    Columns
    -------
    id            : primary key
    full_name     : admin's full name (US-1.1)
    email         : unique login email  (US-1.1, US-1.2)
    password_hash : bcrypt/sha256 hash — plain-text passwords are NEVER stored (US-1.1 Crucial)
    created_at    : timestamp of account creation
    opportunities : relationship back-ref to all opportunities created by this admin
    """

    __tablename__ = 'admin'

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # One admin → many opportunities
    opportunities = db.relationship(
        'Opportunity',
        backref='creator',
        lazy=True,
        cascade='all, delete-orphan',
    )

    # ------------------------------------------------------------------ #
    # Password helpers                                                     #
    # ------------------------------------------------------------------ #

    def set_password(self, plain_password: str) -> None:
        """Hash *plain_password* and store the result."""
        self.password_hash = generate_password_hash(plain_password, method='pbkdf2:sha256')

    def check_password(self, plain_password: str) -> bool:
        """Return True if *plain_password* matches the stored hash."""
        return check_password_hash(self.password_hash, plain_password)

    # Flask-Login requires get_id() to return a string
    def get_id(self) -> str:
        return str(self.id)

    def __repr__(self) -> str:
        return f'<Admin {self.email}>'


class Opportunity(db.Model):
    """
    Represents an opportunity created by an admin.

    Columns
    -------
    id                  : primary key
    name                : opportunity title / name (US-2.2)
    duration            : e.g. "3 months", "6 weeks"
    start_date          : ISO date string  (stored as String for flexibility)
    description         : short description shown on cards
    skills              : comma-separated list of skills to gain
    category            : one of the allowed categories (US-2.2)
    future_opportunities: free-text field about future scope
    max_applicants      : optional integer cap on applicants
    created_at          : timestamp
    admin_id            : Foreign Key → Admin.id  (US-2.3)
    """

    __tablename__ = 'opportunity'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    duration = db.Column(db.String(100), nullable=False)
    start_date = db.Column(db.String(20), nullable=False)
    description = db.Column(db.Text, nullable=False)
    skills = db.Column(db.Text, nullable=False)          # stored as comma-separated string
    category = db.Column(db.String(50), nullable=False)
    future_opportunities = db.Column(db.Text, nullable=False)
    max_applicants = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Foreign key linking to the admin who created this opportunity (US-2.3)
    admin_id = db.Column(db.Integer, db.ForeignKey('admin.id'), nullable=False)

    # ------------------------------------------------------------------ #
    # Serialisation helper                                                 #
    # ------------------------------------------------------------------ #

    def to_dict(self) -> dict:
        """Return a JSON-serialisable dictionary of this opportunity."""
        return {
            'id': self.id,
            'name': self.name,
            'duration': self.duration,
            'start_date': self.start_date,
            'description': self.description,
            # Return skills as a list so the frontend can render tags
            'skills': [s.strip() for s in self.skills.split(',') if s.strip()],
            'category': self.category,
            'future_opportunities': self.future_opportunities,
            'max_applicants': self.max_applicants,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return f'<Opportunity {self.name} (admin_id={self.admin_id})>'
