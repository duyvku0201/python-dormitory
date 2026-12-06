"""Password hashing and verification helpers."""

from werkzeug.security import check_password_hash, generate_password_hash

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
_DUMMY_HASH = generate_password_hash("dummy-timing-balance-password")


def validate_password_strength(plain_password: str) -> str:
    """Validate password type, length bounds, and non-whitespace content."""
    if not isinstance(plain_password, str):
        raise ValueError("Password must be a string")
    if not plain_password.strip() or len(plain_password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long")
    if len(plain_password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"Password must not exceed {MAX_PASSWORD_LENGTH} characters")
    return plain_password


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Werkzeug's default strong algorithm."""
    validated = validate_password_strength(plain_password)
    return generate_password_hash(validated)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored hash."""
    if (
        not isinstance(plain_password, str)
        or not plain_password
        or len(plain_password) > MAX_PASSWORD_LENGTH
        or not password_hash
    ):
        return False
    return check_password_hash(password_hash, plain_password)


def dummy_verify_password(plain_password: str) -> None:
    """Perform a dummy hash check to balance timing when a user is not found."""
    if isinstance(plain_password, str) and plain_password and len(plain_password) <= MAX_PASSWORD_LENGTH:
        check_password_hash(_DUMMY_HASH, plain_password)
