"""Multi-user authentication, HS256 JWT tokens, push tokens, and calendar watches."""

from .service import (
    AuthError,
    AuthStore,
    EmailAlreadyExistsError,
    InvalidCredentialsError,
    InvalidTokenError,
    InviteRequiredError,
    hash_password,
    issue_jwt,
    verify_jwt,
    verify_password,
)

__all__ = [
    "AuthError",
    "AuthStore",
    "EmailAlreadyExistsError",
    "InvalidCredentialsError",
    "InvalidTokenError",
    "InviteRequiredError",
    "hash_password",
    "issue_jwt",
    "verify_jwt",
    "verify_password",
]
