# Qatar Foundation — Admin Portal Backend

A **Python + Flask** REST API backend that powers the existing Admin Portal UI (sky/admin.html).

---

## Project Structure

```
qatar_foundation_admin/
├── app.py              # Flask app factory & entry point
├── config.py           # Configuration (DB URI, secret key, session lifetime)
├── models.py           # SQLAlchemy models: Admin, Opportunity
├── routes.py           # All API endpoints (Auth + Opportunity CRUD)
├── requirements.txt    # Python dependencies
├── .env                # Environment variables (copy & customise)
├── admin_portal.db     # SQLite database (auto-created on first run)
└── sky/                # Frontend files — DO NOT MODIFY
    ├── admin.html
    ├── admin.css
    └── admin.js
```

---

## Quick Start

### 1. Clone / navigate to the project

```bash
cd qatar_foundation_admin
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv

# macOS / Linux
source venv/bin/activate

# Windows
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. (Optional) Configure environment variables

```bash
cp .env .env.local   # Edit .env with your SECRET_KEY / DATABASE_URL
```

### 5. Run the server

```bash
python app.py
```

The server starts at **http://localhost:5000**. Open that URL in your browser to see the Admin Portal.

---

## API Endpoints

### Task 1 — Authentication

| Method | URL | Story | Description |
|--------|-----|-------|-------------|
| `POST` | `/api/signup` | US-1.1 | Register a new admin account |
| `POST` | `/api/login` | US-1.2 | Login with email + password |
| `POST` | `/api/logout` | US-1.2 | Logout the current admin |
| `POST` | `/api/forgot-password` | US-1.3 | Request a password-reset link (logged to console) |
| `GET` | `/api/reset-password/<token>` | US-1.3 | Validate a reset token |
| `POST` | `/api/reset-password/<token>` | US-1.3 | Apply new password using a valid token |

### Task 2 — Opportunity Management

| Method | URL | Story | Description |
|--------|-----|-------|-------------|
| `GET` | `/api/opportunities` | US-2.1 | List all opportunities for the logged-in admin |
| `POST` | `/api/opportunities` | US-2.2 | Create a new opportunity |
| `GET` | `/api/opportunities/<id>` | US-2.4 | Get full details of one opportunity |
| `PUT` | `/api/opportunities/<id>` | US-2.5 | Edit an existing opportunity |
| `DELETE` | `/api/opportunities/<id>` | US-2.6 | Permanently delete an opportunity |

---

## Request / Response Formats

### POST /api/signup
```json
{
  "full_name": "Alice Admin",
  "email": "alice@qf.org.qa",
  "password": "Secure123!",
  "confirm_password": "Secure123!"
}
```

### POST /api/login
```json
{
  "email": "alice@qf.org.qa",
  "password": "Secure123!",
  "remember_me": true
}
```

### POST /api/opportunities
```json
{
  "name": "Full Stack Development Internship",
  "duration": "3 months",
  "start_date": "2025-09-01",
  "description": "Hands-on internship covering React and Flask.",
  "skills": "React, Flask, SQLAlchemy, REST APIs",
  "category": "Technology",
  "future_opportunities": "Full-time role offer for top performers.",
  "max_applicants": 20
}
```

### Standard success response
```json
{
  "status": "success",
  "message": "Opportunity created.",
  "data": { ... }
}
```

### Standard error response
```json
{
  "status": "error",
  "message": "Passwords do not match."
}
```

---

## Security Notes

- Passwords are **never stored in plain text** — hashed with `pbkdf2:sha256` via Werkzeug.
- Login errors always return the generic message `"Invalid email or password"` (US-1.2) — the response never reveals which field is wrong.
- Forgot-password always returns the same success message regardless of whether the email exists (US-1.3 — prevents email enumeration).
- Password-reset tokens are signed with `itsdangerous` and expire after **1 hour** (US-1.3).
- Every opportunity endpoint is protected with `@login_required`; ownership is verified before any read/write/delete (US-2.3, US-2.5, US-2.6).
- `Remember Me` extends the session cookie lifetime to 30 days; without it the session ends when the browser closes (US-1.2).

---

## Switching to PostgreSQL

1. Install the driver: `pip install psycopg2-binary`
2. Set `DATABASE_URL` in `.env`:
   ```
   DATABASE_URL=postgresql://user:password@localhost:5432/qatar_admin_db
   ```
3. Restart the server — tables are created automatically.

---

## Running Tests (manual)

Use `curl` or a tool like **Postman** / **Insomnia**:

```bash
# Sign up
curl -X POST http://localhost:5000/api/signup \
  -H "Content-Type: application/json" \
  -d '{"full_name":"Test Admin","email":"test@qf.qa","password":"Test1234","confirm_password":"Test1234"}'

# Login
curl -X POST http://localhost:5000/api/login \
  -H "Content-Type: application/json" \
  -c cookies.txt \
  -d '{"email":"test@qf.qa","password":"Test1234","remember_me":false}'

# List opportunities (authenticated)
curl http://localhost:5000/api/opportunities -b cookies.txt
```
