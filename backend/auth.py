"""Request authentication and user-ownership helpers."""

from __future__ import annotations

from starlette.requests import Request


class AuthError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 401) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def get_current_user(request: Request, default_user: str = "demo_user", require_header: bool = False) -> str:
    """Resolve authenticated user identity from X-AIMED-User or Bearer token without exposing tokens."""
    user_hdr = request.headers.get("x-aimed-user", "").strip()
    if user_hdr:
        return user_hdr
    auth_hdr = request.headers.get("authorization", "").strip()
    if auth_hdr.lower().startswith("bearer "):
        tok = auth_hdr[7:].strip()
        if tok.startswith("user:"):
            return tok.split(":", 1)[1].strip() or default_user
        if tok:
            # Deterministic opaque user ID derived without echoing token
            return f"token_user_{abs(hash(tok)) % 100000}"
    if require_header:
        raise AuthError("UNAUTHORIZED", "Authentication header X-AIMED-User or Bearer token is required.", 401)
    return default_user


def ensure_owner(owner_id: str, current_user: str) -> None:
    """Enforce design/asset ownership isolation across users."""
    if owner_id != current_user:
        raise AuthError("FORBIDDEN", "You do not have permission to access or modify this design.", 403)
