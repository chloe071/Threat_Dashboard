"""Start the dashboard with sample data. Usage: python demo.py

Uses its own database (demo_data/), recreated on every run. The login is
generated fresh and printed below. No internet connection is needed.
"""
import os
import secrets
from pathlib import Path

DEMO_DIR = Path(__file__).resolve().parent / "demo_data"
DEMO_DIR.mkdir(exist_ok=True)
DB_FILE = DEMO_DIR / "demo.db"
DB_FILE.unlink(missing_ok=True)
os.environ["DATABASE_URL"] = f"sqlite:///{DB_FILE.as_posix()}"

from app import add_sample_indicators, app, db  # noqa: E402
from ingestion import ingest_local_feed  # noqa: E402
from models import User  # noqa: E402


def seed():
    password = "demo-" + secrets.token_hex(6)
    with app.app_context():
        user = User(username="demo")
        user.set_password(password)
        db.session.add(user)
        ingest_local_feed(db)
        add_sample_indicators()
    return password


if __name__ == "__main__":
    demo_password = seed()
    port = int(os.environ.get("PORT", 5001))
    print("\n" + "=" * 52)
    print(f"  Open:      http://127.0.0.1:{port}")
    print("  Username:  demo")
    print(f"  Password:  {demo_password}")
    print("  Stop with Ctrl+C")
    print("=" * 52 + "\n", flush=True)
    app.run(port=port)
