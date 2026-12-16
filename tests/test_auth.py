"""Stage 7 authentication tests: registration, hashing, login, rate-limit, and profile."""

from app.models import User
from app.routes.auth import clear_login_rate_limits


def test_register_validates_inputs_and_hashes_password(app, client):
    """Verify registration enforces strength rules, blocks duplicates, and hashes passwords."""
    # Weak password rejected
    bad_pw = client.post(
        "/auth/register",
        data={
            "name": "Aarav",
            "email": "aarav@example.com",
            "password": "short",
            "confirm_password": "short",
        },
    )
    assert bad_pw.status_code == 400

    # Valid registration succeeds
    ok = client.post(
        "/auth/register",
        data={
            "name": "Aarav Sharma",
            "email": "Aarav@Example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
        follow_redirects=True,
    )
    assert ok.status_code == 200
    assert "Welcome to PriceWise AI, Aarav Sharma!" in ok.get_data(as_text=True)

    with app.app_context():
        user = User.query.filter_by(email="aarav@example.com").first()
        assert user is not None
        assert user.password_hash != "Password123"

    # Log out and verify duplicate email is rejected
    client.post("/auth/logout")
    dup = client.post(
        "/auth/register",
        data={
            "name": "Other",
            "email": "aarav@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert dup.status_code == 409


def test_login_logout_remember_and_rate_limit(app, client):
    """Verify login/logout flow, safe next redirect, and 5-attempt rate limit."""
    clear_login_rate_limits()
    client.post(
        "/auth/register",
        data={
            "name": "Priya Patel",
            "email": "priya@example.com",
            "password": "MyPass2026",
            "confirm_password": "MyPass2026",
        },
    )
    client.post("/auth/logout")

    # 5 failed attempts trigger rate limit on 6th
    for _ in range(5):
        resp = client.post(
            "/auth/login",
            data={"email": "priya@example.com", "password": "WrongPassword1"},
        )
        assert resp.status_code == 401

    blocked = client.post(
        "/auth/login",
        data={"email": "priya@example.com", "password": "MyPass2026"},
    )
    assert blocked.status_code == 429

    clear_login_rate_limits()

    # Safe local next redirect works; external redirect is ignored
    ext_login = client.post(
        "/auth/login?next=https://evil.example.com",
        data={"email": "priya@example.com", "password": "MyPass2026", "remember": "on"},
    )
    assert ext_login.status_code == 302
    assert "evil.example.com" not in ext_login.headers["Location"]

    client.post("/auth/logout")
    local_login = client.post(
        "/auth/login?next=/wishlist",
        data={"email": "priya@example.com", "password": "MyPass2026"},
    )
    assert local_login.status_code == 302
    assert local_login.headers["Location"].endswith("/wishlist")


def test_profile_edit_and_password_change(app, client):
    """Verify authenticated profile edit, notification toggle, and password change."""
    clear_login_rate_limits()
    client.post(
        "/auth/register",
        data={
            "name": "Rohan",
            "email": "rohan@example.com",
            "password": "Initial99",
            "confirm_password": "Initial99",
        },
    )

    update_resp = client.post(
        "/auth/profile",
        data={
            "action": "update_profile",
            "name": "Rohan Verma",
            "email": "rohan@example.com",
        },
        follow_redirects=True,
    )
    assert update_resp.status_code == 200
    assert "Profile settings updated." in update_resp.get_data(as_text=True)

    with app.app_context():
        user = User.query.filter_by(email="rohan@example.com").first()
        assert user.name == "Rohan Verma"
        assert user.email_notifications_enabled is False

    pw_resp = client.post(
        "/auth/profile",
        data={
            "action": "change_password",
            "current_password": "Initial99",
            "new_password": "UpdatedPass2026",
            "confirm_password": "UpdatedPass2026",
        },
        follow_redirects=True,
    )
    assert "Password changed successfully." in pw_resp.get_data(as_text=True)

    client.post("/auth/logout")
    relogin = client.post(
        "/auth/login",
        data={"email": "rohan@example.com", "password": "UpdatedPass2026"},
    )
    assert relogin.status_code == 302
