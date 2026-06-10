# Laysco2009 Investment Club – Financial Management System

A complete web-based financial management system for **Laysco2009 Investment Club**.

---

## 🚀 Quick Start

### Requirements
- Python 3.8+
- pip

### Installation

```bash
# 1. Install dependencies
pip install flask werkzeug python-dotenv

# 2. Run the application
python app.py
```

Open your browser and go to: **http://localhost:5000**

---

## 🔑 Default Login Credentials

| Role | Email | Password |
|------|-------|----------|
| Chairperson | chair@laysco2009.org | Chair@2009 |
| Treasurer | treasurer@laysco2009.org | Treasurer@2009 |
| Secretary | secretary@laysco2009.org | Secretary@2009 |
| Members | l001@laysco2009.org, l003@laysco2009.org ... | Member@2009 |

> ⚠️ **Change all passwords immediately after first login!**

---

## 👥 User Roles

### Admin Roles (Chairperson, Treasurer, Secretary)
- Full admin dashboard with financial overview
- Approve/reject savings entries (requires 2 of 3 signatories)
- Approve/reject loan applications (requires all 3 signatories)
- **Manually create loans for members** (with custom dates and terms)
- **Record loan repayments** (partial or full)
- **Edit existing loan records** (amount, dates, outstanding, status)
- **Delete loan records** (with audit logging)
- Approve/reject withdrawal requests
- Record member savings (Treasurer only, or members can record their own)
- Record expenses
- Manage member accounts (activate/deactivate)
- Reset member passwords
- View complete club account statement
- Register new members via join requests

### Member Role
- Personal dashboard with savings overview
- View savings history and contribution statement
- Apply for loans (up to 70% of approved savings)
- Request withdrawals
- View full financial statement
- Change password

---

## 💰 Financial Rules

- **Loan eligibility**: Up to 70% of approved savings
- **Interest rate**: 10% per annum
- **Loan term**: 120 days
- **Penalty**: 5% per month after due date (compound)
- **Joining fee**: UGX 25,000
- **Savings approval**: Requires Chairperson + Secretary (2/2)
- **Loan approval**: Requires all 3 signatories (3/3)

---

## 🗂️ Project Structure

```
laysco2009/
├── app.py              # Main Flask application (all routes)
├── database.py         # Database initialization & queries
├── models.py           # Business logic (LoanManager)
├── laysco2009.db       # SQLite database
├── requirements.txt
├── static/
│   ├── css/style.css
│   └── js/main.js
└── templates/          # 29 HTML templates
    ├── base.html       # Layout with sidebar & navbar
    ├── index.html      # Public homepage
    ├── login.html      # Login with show/hide password
    ├── dashboard.html  # Member dashboard (2×4 action grid)
    ├── admin_reports.html  # Admin dashboard with charts
    └── ...
```

---

## 🎨 Design System

The UI uses a dark navy & gold theme with:
- **Primary color**: Navy `#0B1437`
- **Accent**: Gold `#D4A843`
- **Font**: Plus Jakarta Sans + Space Grotesk
- Sidebar navigation, responsive layout
- Chart.js for savings contribution charts

---

## 🔒 Security Features

- Session timeout (10 minutes inactivity)
- Account lockout after 3 failed login attempts
- Password strength enforcement (8+ chars, upper/lower/number/special)
- Multi-signatory approval for all financial transactions
- Audit log for all actions
- Password show/hide toggle on login

---

## 🖥️ Network Access

To allow access from other devices on the same network:
```bash
python app.py
# Server starts on 0.0.0.0:5000
# Members access via: http://YOUR_IP:5000
```

---

## ☁️ Deployment to Render

This app is ready to deploy to Render with a persistent disk for SQLite.

1. Push this repo to GitHub.
2. In Render, create a new **Web Service**.
3. Use `pip install -r requirements.txt` as the build command.
4. Use `gunicorn app:app --bind 0.0.0.0:$PORT` as the start command.
5. Add environment variables:
   - `SECRET_KEY` = a strong secret value
   - `FLASK_DEBUG` = `False`
   - `DB_PATH` = `/data/laysco2009.db`
6. Attach a Render persistent disk mounted at `/data`.

Render will use `render.yaml`, `Procfile`, and `requirements.txt` for deployment.

> Note: SQLite is fine for small deployments, but use PostgreSQL or MySQL for larger production usage.

