from __future__ import annotations

import hmac

from fastapi import Request
from itsdangerous import BadSignature, URLSafeSerializer

COOKIE_NAME = "ragdemo_session"


def serializer(secret: str) -> URLSafeSerializer:
    return URLSafeSerializer(secret, salt="ragdemo-auth")


def credentials_match(username: str, password: str, expected_username: str, expected_password: str) -> bool:
    return hmac.compare_digest(username, expected_username) and hmac.compare_digest(password, expected_password)


def make_session_cookie(secret: str, username: str) -> str:
    return serializer(secret).dumps({"username": username})


def read_session_cookie(request: Request, secret: str) -> str | None:
    value = request.cookies.get(COOKIE_NAME)
    if not value:
        return None
    try:
        payload = serializer(secret).loads(value)
    except BadSignature:
        return None
    return payload.get("username")
