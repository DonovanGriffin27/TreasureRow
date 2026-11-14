
import pytest
from flask import Flask
from itsdangerous import URLSafeTimedSerializer

from services import password_reset_service as reset


@pytest.fixture
def app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "test-secret-key"
    return app


# TC-FP-01: Generate and validate a reset token
def test_valid_reset_token(app, monkeypatch):
    with app.app_context():
        user = (1, "student", "student@my.hamptonu.edu", "old_hash")

        monkeypatch.setattr(
            reset, "get_user_by_id", lambda user_id: user
        )

        token = reset.make_reset_token(user[0], user[3])

        result, error = reset.check_reset_token(token)

        assert result == user
        assert error is None


# TC-FP-02: Unknown email should not send an email
def test_unknown_email(app, monkeypatch):
    sent_emails = []

    monkeypatch.setattr(
        reset, "get_user_by_email", lambda email: None
    )

    monkeypatch.setattr(
        reset, "send_email",
        lambda *args: sent_emails.append(args)
    )

    with app.app_context():
        reset.send_reset_email("unknown@example.com")

    assert len(sent_emails) == 0


# TC-FP-03: Expired reset token
def test_expired_reset_token(app, monkeypatch):
    with app.app_context():
        user = (1, "student", "student@my.hamptonu.edu", "old_hash")

        monkeypatch.setattr(
            reset, "get_user_by_id", lambda user_id: user
        )

        token = reset.make_reset_token(user[0], user[3])

        monkeypatch.setattr(reset, "RESET_TOKEN_MINUTES", -1)

        result, error = reset.check_reset_token(token)

        assert result is None
        assert error == "expired"


# TC-FP-04: Previously used reset token
def test_reused_reset_token(app, monkeypatch):
    with app.app_context():
        original_user = (
            1, "student", "student@my.hamptonu.edu", "old_hash"
        )

        monkeypatch.setattr(
            reset, "get_user_by_id",
            lambda user_id: (
                1, "student", "student@my.hamptonu.edu", "new_hash"
            )
        )

        token = reset.make_reset_token(
            original_user[0], original_user[3]
        )

        result, error = reset.check_reset_token(token)

        assert result is None
        assert error == "invalid"


# Verify that a valid password reset updates the password
def test_reset_password(monkeypatch):
    updated_passwords = []

    monkeypatch.setattr(
        reset, "hash_password",
        lambda password: "hashed_" + password
    )

    monkeypatch.setattr(
        reset, "update_user_password",
        lambda user_id, password_hash:
            updated_passwords.append((user_id, password_hash))
    )

    reset.reset_password(1, "NewPassword123!")

    assert updated_passwords == [
        (1, "hashed_NewPassword123!")
    ]
