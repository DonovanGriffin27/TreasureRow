"""Automated tests for the Change Password feature (Account > Security tab).

Run from the application root:
    python3 -m pytest backend/tests/test_change_password.py -v

Test IDs match the Change Password cases in the Test Specification
(TC-CP-01 to TC-CP-06). The user lookup and password save are mocked, so no
real account is changed. Password hashing and checking use the real app code.
"""

import os
import sys

import pytest

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from controllers import auth_controller
from utils.auth_utils import hash_password, verify_password

CURRENT_PASSWORD = "CurrentPass123!"
NEW_PASSWORD = "BrandNewPass456!"
CHANGE_URL = "/auth/account/change-password"


@pytest.fixture
def app():
    app = create_app()
    app.config.update(TESTING=True)
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def account(monkeypatch):
    """A fake signed-in user. Saved passwords are stored on this dict."""
    stored = {"user": [7, "cp_student", "cp_student@my.hamptonu.edu",
                       hash_password(CURRENT_PASSWORD)],
              "saves": 0}

    def fake_get_user_by_id(user_id):
        return stored["user"] if user_id == stored["user"][0] else None

    def fake_update_user_password(user_id, new_hash):
        stored["user"][3] = new_hash
        stored["saves"] += 1

    monkeypatch.setattr(auth_controller, "get_user_by_id", fake_get_user_by_id)
    monkeypatch.setattr(auth_controller, "update_user_password", fake_update_user_password)
    return stored


def sign_in(client, account):
    with client.session_transaction() as session:
        session["user"] = account["user"][1]
        session["role"] = "user"
        session["user_id"] = account["user"][0]


def change_password(client, current, new, confirm):
    return client.post(CHANGE_URL, data={
        "current_password": current,
        "new_password": new,
        "confirm_password": confirm,
    })


def flashed(client):
    with client.session_transaction() as session:
        return session.get("_flashes", [])


def assert_rejected(client, response, account, message):
    """The request bounces back to the Security tab with an error and no save."""
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/auth/account#security")
    assert ("password_error", message) in flashed(client)
    assert account["saves"] == 0
    assert verify_password(account["user"][3], CURRENT_PASSWORD)


def test_valid_change(client, account):
    """Correct current password + valid matching new password updates the password."""
    sign_in(client, account)
    response = change_password(client, CURRENT_PASSWORD, NEW_PASSWORD, NEW_PASSWORD)

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/auth/account#security")
    assert ("password_success", "Your password has been updated.") in flashed(client)
    assert account["saves"] == 1
    # New password works, old one no longer does.
    assert verify_password(account["user"][3], NEW_PASSWORD)
    assert not verify_password(account["user"][3], CURRENT_PASSWORD)


def test_wrong_current_password(client, account):
    sign_in(client, account)
    response = change_password(client, "WrongPass999!", NEW_PASSWORD, NEW_PASSWORD)
    assert_rejected(client, response, account, "Your current password is incorrect.")


def test_mismatched_new_passwords(client, account):
    sign_in(client, account)
    response = change_password(client, CURRENT_PASSWORD, NEW_PASSWORD, "SomethingElse789!")
    assert_rejected(client, response, account, "New passwords don't match.")


def test_password_too_short(client, account):
    sign_in(client, account)
    response = change_password(client, CURRENT_PASSWORD, "short", "short")

    assert response.status_code == 302
    errors = [msg for cat, msg in flashed(client) if cat == "password_error"]
    assert len(errors) == 1 and "8" in errors[0]
    assert account["saves"] == 0
    assert verify_password(account["user"][3], CURRENT_PASSWORD)


def test_same_as_current(client, account):
    sign_in(client, account)
    response = change_password(client, CURRENT_PASSWORD, CURRENT_PASSWORD, CURRENT_PASSWORD)
    assert_rejected(client, response, account,
                    "Your new password must be different from your current password.")


def test_forgot_password_link_on_security_tab(client, account):
    """The account page's Change Password section links to Forgot Password."""
    sign_in(client, account)
    response = client.get("/auth/account")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'href="/auth/forgot-password"' in html
    assert client.get("/auth/forgot-password").status_code == 200


def test_change_password_requires_sign_in(client, account):
    """Signed-out users are sent to login and nothing is saved."""
    response = change_password(client, CURRENT_PASSWORD, NEW_PASSWORD, NEW_PASSWORD)

    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]
    assert account["saves"] == 0
