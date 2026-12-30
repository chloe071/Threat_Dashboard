"""Security regression tests: protected pages require login."""
import os
import sys
import tempfile

# Use a temporary database so tests never touch real data.
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from app import app, db
from ingestion.feeds import parse_text_feed
from models import User


@pytest.fixture
def client():
    app.config.update(TESTING=True)
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username="test-user").first():
            u = User(username="test-user")
            u.set_password("correct-password")
            db.session.add(u)
            db.session.commit()
    with app.test_client() as c:
        yield c
    with app.app_context():
        User.query.filter_by(username="test-user").delete()
        db.session.commit()


def test_dashboard_redirects_anonymous_users(client):
    resp = client.get("/")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_indicator_detail_requires_login(client):
    resp = client.get("/indicator/1")
    assert resp.status_code in (302, 401)


def test_wrong_password_is_rejected(client):
    resp = client.post("/login", data={"username": "test-user", "password": "wrong"})
    assert resp.status_code == 200
    assert b"Invalid credentials" in resp.data


def test_correct_password_logs_in(client):
    resp = client.post("/login", data={"username": "test-user", "password": "correct-password"})
    assert resp.status_code == 302


def login(client):
    client.post("/login", data={"username": "test-user", "password": "correct-password"})


def test_recent_indicators_panel_is_filled(client):
    app.test_cli_runner().invoke(args=["init-db"])
    login(client)
    page = client.get("/").get_data(as_text=True)
    panel = page.split("Recent indicators")[1].split("</ul>")[0]
    assert "malicious-example.com" in panel
    assert page.count("<div") == page.count("</div>")


def test_init_db_keeps_user_accounts(client):
    app.test_cli_runner().invoke(args=["init-db"])
    with app.app_context():
        assert User.query.filter_by(username="test-user").first()


def test_local_feed_import_does_not_create_duplicates(client):
    runner = app.test_cli_runner()
    runner.invoke(args=["init-db"])
    assert "3 added, 0 updated" in runner.invoke(args=["ingest-feeds", "--local"]).output
    assert "0 added, 3 updated" in runner.invoke(args=["ingest-feeds", "--local"]).output


def test_text_feed_stops_at_limit():
    lines = iter(["# comment", "", "a.test", "a.test", "b.test", "c.test"])
    found = parse_text_feed(lines, "src", "domain", limit=2)
    assert [i["indicator"] for i in found] == ["a.test", "b.test"]
    assert next(lines) == "c.test"  # the rest of the feed was never read

