import os
import click
from flask import Flask, flash, redirect, render_template, request, url_for
from models import db, init_db, ThreatIndicator
from sqlalchemy import func 
from flask_login import LoginManager, login_user, logout_user, login_required
from models import User

# ---------- Config & App Setup ---------- #

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "threatintel.db")

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL") or f"sqlite:///{DB_PATH}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or os.urandom(32).hex()
app.config["SESSION_COOKIE_NAME"] = "threat_session"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

login_manager = LoginManager(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# initialize db + create tables
init_db(app)

# ---------- CLI helper to init DB with sample data ---------- #

def add_sample_indicators():
    """Insert the three built-in sample indicators."""
    db.session.add_all([
        ThreatIndicator(indicator="192.168.10.5", type="ip", source="SampleFeedA",
                        score=20, tags="internal,suspicious"),
        ThreatIndicator(indicator="malicious-example.com", type="domain", source="SampleFeedB",
                        score=80, tags="phishing,high-risk"),
        ThreatIndicator(indicator="http://bad-url.example/path", type="url", source="SampleFeedA",
                        score=60, tags="malware,download"),
    ])
    db.session.commit()

@app.cli.command("init-db")
def init_db_command():
    """Reset the indicators and add some samples. User accounts are kept."""
    ThreatIndicator.query.delete()
    add_sample_indicators()
    print("Database initialized with sample data.")

# ---------- Routes ---------- #

@app.route("/")
@login_required
def dashboard():
    # Filters from query params
    indicator_type = request.args.get("type", "").strip()
    source = request.args.get("source", "").strip()

    query = ThreatIndicator.query

    if indicator_type:
        query = query.filter(ThreatIndicator.type == indicator_type)

    if source:
        query = query.filter(ThreatIndicator.source == source)

    indicators = (
        query.order_by(ThreatIndicator.score.desc())
        .limit(100)
        .all()
    )

    # For dropdowns
    distinct_types = [row[0] for row in db.session.query(ThreatIndicator.type).distinct()]
    distinct_sources = [row[0] for row in db.session.query(ThreatIndicator.source).distinct()]

    total_count = db.session.query(func.count(ThreatIndicator.id)).scalar()

    high_count = (
        db.session.query(func.count(ThreatIndicator.id))
        .filter(ThreatIndicator.score >= 70)
        .scalar()
    )

    count_by_type = (
        db.session.query(ThreatIndicator.type, func.count(ThreatIndicator.id))
        .group_by(ThreatIndicator.type)
        .all()
    )

    recent_indicators = (
        ThreatIndicator.query.order_by(ThreatIndicator.first_seen.desc())
        .limit(5)
        .all()
    )

    return render_template(
        "dashboard.html",
        indicators=indicators,
        indicator_type=indicator_type,
        source=source,
        distinct_types=distinct_types,
        distinct_sources=distinct_sources,
        total_count=total_count,
        high_count=high_count,
        count_by_type=count_by_type,
        recent_indicators=recent_indicators,
    )

from ingestion import DEFAULT_LIMIT, ingest_all_feeds_into_db, ingest_local_feed

@app.cli.command("ingest-feeds")
@click.option("--limit", default=DEFAULT_LIMIT, show_default=True, type=click.IntRange(1),
              help="Maximum indicators to read from the online feed.")
@click.option("--local", is_flag=True, help="Only load feeds/domains.txt (works offline).")
def ingest_feeds_command(limit, local):
    """Fetch threat feeds and store indicators in the database."""
    added, updated = ingest_local_feed(db)
    if not local:
        more_added, more_updated = ingest_all_feeds_into_db(db, limit)
        added, updated = added + more_added, updated + more_updated
    print(f"Finished ingesting feeds: {added} added, {updated} updated.")

@app.route("/indicator/<int:ind_id>")
@login_required
def indicator_detail(ind_id):
    ind = ThreatIndicator.query.get_or_404(ind_id)
    return render_template("indicator_detail.html", indicator=ind)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Invalid credentials", "danger")
        return render_template("login.html")

    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

# ---------- Entry point ---------- #

if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", 5001)), debug=os.environ.get("FLASK_DEBUG") == "1")
