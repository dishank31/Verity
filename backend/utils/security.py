"""Password hashing using Argon2id via pwdlib.

Never store or log plaintext passwords. Only `hash_password` output
(the Argon2id hash) is persisted.
"""
import re
from pwdlib import PasswordHash

# Argon2id with sensible defaults (pwdlib picks recommended parameters).
_password_hasher = PasswordHash.recommended()

# Password policy
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password with Argon2id. Returns the hash string."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash."""
    try:
        return _password_hasher.verify(plain_password, password_hash)
    except Exception:
        return False


def validate_password_strength(password: str) -> tuple[bool, str]:
    """Enforce a sensible password policy.

    Returns (is_valid, error_message). error_message is empty when valid.
    """
    if not password:
        return False, "Password is required."
    if len(password) < MIN_PASSWORD_LENGTH:
        return False, f"Password must be at least {MIN_PASSWORD_LENGTH} characters."
    if len(password) > MAX_PASSWORD_LENGTH:
        return False, f"Password must be at most {MAX_PASSWORD_LENGTH} characters."
    if not re.search(r"[A-Za-z]", password):
        return False, "Password must contain at least one letter."
    if not re.search(r"\d", password):
        return False, "Password must contain at least one digit."
    return True, ""
