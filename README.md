# Mini Threat Intel Dashboard

![tests](https://github.com/chloe071/Threat_Dashboard/actions/workflows/tests.yml/badge.svg)

A Flask-based threat intelligence dashboard that ingests indicators of compromise (IOCs) from feeds and presents them in a simple analyst-style UI with authentication.

<!-- Screenshot: add docs/dashboard.png and uncomment the line below -->
<!-- ![Dashboard screenshot](docs/dashboard.png) -->

## Quick Demo

```bash
git clone https://github.com/chloe071/Threat_Dashboard.git
cd Threat_Dashboard
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
python demo.py
```

On Windows, use `python -m venv venv` for the third line. The terminal prints the address and a fresh demo login.

1. Open the address before logging in: you are sent to the login page.
2. Log in with the printed username and password.
3. Point out the totals and the **Recent indicators** panel.
4. Filter by **Type** `domain`, then click **Apply Filters**.
5. Open `malicious-example.com` to see its score, tags, and dates.

Page styling loads from the internet; no feeds are downloaded. The demo uses its own database in `demo_data/`, which is recreated on every run.

## Features

- Web dashboard showing threat indicators (IP, domain, URL)
- Filter by **type** and **source**
- Summary stats: total indicators, high-severity indicators (score >= 70), counts by type
- **Recent indicators** panel with severity badges
- Indicator **detail page** for drill-down
- CLI command to **ingest feeds** into the database
- **Authentication** with Flask-Login and hashed passwords

## Tech Stack

- Python / Flask
- Flask-SQLAlchemy (SQLite)
- Flask-Login (session-based auth)
- Bootstrap 5
- pytest + GitHub Actions

## Project Structure

```text
Threat_Dashboard/
├── app.py              # Flask app, routes, CLI commands
├── create_user.py      # Creates a local login user
├── models/
│   ├── __init__.py     # Exports db, init_db, models
│   └── db.py           # SQLAlchemy models + init_db
├── ingestion/
│   └── feeds.py        # Feed ingestion logic
├── feeds/domains.txt   # Sample feed
├── templates/          # base, dashboard, indicator_detail, login
├── static/styles.css
├── demo.py             # Starts the app with sample data
├── data/               # SQLite database (created on first run, not in Git)
└── tests/test_auth.py  # Login, dashboard, and feed tests
```

## Getting Started

### 1. Clone and set up a virtual environment

```bash
git clone https://github.com/chloe071/Threat_Dashboard.git
cd Threat_Dashboard
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Set a secret key

```bash
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
```

If `SECRET_KEY` is not set, a random key is generated at startup (sessions reset when the app restarts).

### 3. Initialize the database with sample data

```bash
flask --app app.py init-db
```

This replaces all indicators with three samples. User accounts are kept.

### 4. Create a user

```bash
python create_user.py analyst
```

You'll be prompted for a password (minimum 8 characters). Nothing is hardcoded.

### 5. Run the app

```bash
python app.py
```

Open http://127.0.0.1:5001 and log in with the account you created.

## CLI Commands

| Command | What it does |
|---|---|
| `flask --app app.py init-db` | Replaces all indicators with three samples; keeps user accounts |
| `flask --app app.py ingest-feeds` | Loads `feeds/domains.txt` and the first 500 addresses from an online blocklist (change with `--limit`) |
| `flask --app app.py ingest-feeds --local` | Loads only `feeds/domains.txt`, with no internet needed |

## Running Tests

```bash
pip install pytest
pytest -q
```

The tests verify that anonymous users are redirected from protected pages, wrong passwords are rejected, valid logins succeed, the dashboard panels fill in, and feed imports respect the limit without creating duplicates. They run automatically on every push via GitHub Actions.

## Security Features

- **Authentication required** on the dashboard (`/`) and indicator detail pages via `@login_required`.
- **Hashed passwords** using Werkzeug's `generate_password_hash` / `check_password_hash`.
- **Secret key from environment** instead of a hardcoded value.
- **Cookie hardening**: `SESSION_COOKIE_HTTPONLY` and `SESSION_COOKIE_SAMESITE="Lax"`. Set `SESSION_COOKIE_SECURE = True` when serving over HTTPS.
- **Debug mode off by default** (enable with `FLASK_DEBUG=1` for local development only).
- **Dependabot** checks dependencies weekly.

### Security fix log

During a review I found that the indicator detail page (`/indicator/<id>`) was reachable without logging in, even though the dashboard was protected. I added `@login_required` and a regression test (`test_indicator_detail_requires_login`) to confirm the fix. I also removed a hardcoded secret key and hardcoded demo credentials.

A later check found that the database file in the repository still contained an account with a known password. The database is no longer stored in Git, and each demo run generates its own password.

## Limitations

- No CSRF protection on forms yet
- No security headers (HSTS, CSP, X-Frame-Options) yet
- No roles; every logged-in user has the same access
- No audit logging of logins or ingestion
- SQLite and the Flask development server are for local use only

## Planned Improvements

- CSRF protection (Flask-WTF)
- Security headers
- Analyst vs. admin roles
- Audit log of logins and ingestion actions

## Why This Project

A small but realistic "mini SOC dashboard" that demonstrates full-stack skills (Flask, SQLAlchemy, templates, Bootstrap), security awareness (auth, hashing, session config, tests), and patterns from internal threat intel tools (feeds, indicators, stats, drill-down).
