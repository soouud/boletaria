"""Multi-user authentication, HS256 JWT tokens, push tokens, and calendar watches."""

from .service import (
    AdultRequiredError,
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
    "AdultRequiredError",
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
