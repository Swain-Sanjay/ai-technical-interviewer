from __future__ import annotations

import hashlib
import re
import secrets
from typing import Any

from database.db import (
    create_session_record,
    create_user_record,
    delete_session_record,
    get_user_by_session_token,
    get_user_by_username_or_email,
    user_exists,
)


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _hash_password(password: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}{password}".encode("utf-8")).hexdigest()


def _is_valid_email(email: str) -> bool:
    return bool(EMAIL_PATTERN.match(email))


def create_user(username: str, email: str, password: str) -> tuple[bool, str]:
    """Create a new user account after basic validation."""
    username = username.strip()
    email = email.strip().lower()

    if len(username) < 3:
        return False, "Username must be at least 3 characters long."
    if not _is_valid_email(email):
        return False, "Please enter a valid email address."
    if len(password) < 6:
        return False, "Password must be at least 6 characters long."

    exists, message = user_exists(username, email)
    if exists:
        return False, message

    salt = secrets.token_hex(16)
    password_hash = _hash_password(password, salt)
    create_user_record(username, email, password_hash, salt)
    return True, "Account created successfully."


def login_user(username_or_email: str, password: str) -> tuple[bool, dict[str, Any] | str]:
    """Validate login credentials and return the user record on success."""
    user = get_user_by_username_or_email(username_or_email.strip())
    if not user:
        return False, "No account found with those credentials."

    expected_hash = _hash_password(password, user["salt"])
    if secrets.compare_digest(expected_hash, user["password_hash"]):
        return True, {"id": user["id"], "username": user["username"], "email": user["email"]}

    return False, "Incorrect password."


def create_auth_session(user_id: int) -> str:
    """Create and persist a session token for a user."""
    token = secrets.token_urlsafe(32)
    create_session_record(user_id, token)
    return token


def get_user_from_token(token: str) -> dict[str, Any] | None:
    """Resolve a user from a session token."""
    return get_user_by_session_token(token)


def logout_user(token: str) -> None:
    """Invalidate a user session token."""
    delete_session_record(token)
