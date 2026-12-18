"""Consistent JSON envelope helpers and request context accessors."""

from __future__ import annotations

from typing import Any
from starlette.requests import Request
from starlette.responses import JSONResponse


def ok(data: Any, message: str = "OK", status_code: int = 200) -> JSONResponse:
    return JSONResponse({"success": True, "data": data, "message": message}, status_code=status_code)


def fail(code: str, message: str, status_code: int = 400, details: list[Any] | None = None) -> JSONResponse:
    return JSONResponse(
        {"success": False, "error": {"code": code, "message": message, "details": details or []}},
        status_code=status_code,
    )


def ctx(request: Request) -> Any:
    return request.app.state.ctx
