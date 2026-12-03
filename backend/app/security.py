import hashlib
import os
import secrets
from datetime import timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import select

from .db import Membership, RefreshToken, Session, User, now
from .portfolio import allow_request
from .production import allowed_origins, portfolio, production

SECRET = os.environ.get("JWT_SECRET", "")
if len(SECRET.encode()) < 32 or (production() and SECRET.startswith("replace-")):
    raise RuntimeError("JWT_SECRET must contain at least 32 bytes")

PASSWORD = PasswordHasher(memory_cost=32_768, time_cost=3, parallelism=1) if portfolio() else PasswordHasher()
DUMMY_HASH = PASSWORD.hash(secrets.token_urlsafe(32))
COOKIE = "aureon_refresh"
COOKIE_PATH = "/api/v1/auth"
BEARER = HTTPBearer(auto_error=False)
REDIS = Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"), socket_timeout=2)


def session():
    with Session() as db:
        yield db


def verify_password(password, hashed):
    try:
        return PASSWORD.verify(hashed, password)
    except (VerificationError, InvalidHashError):
        return False


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def browser_request(request: Request):
    if request.headers.get("x-aureon-client") != "browser":
        raise HTTPException(403, "Missing browser request header")
    origin = request.headers.get("origin")
    if (origin or production()) and origin not in allowed_origins():
        raise HTTPException(403, "Origin is not permitted")


def limit_credentials(request: Request):
    client = request.client.host if request.client else "unknown"
    rate_limit("auth:" + digest(client + request.url.path), 20)


def rate_limit(key, maximum, period=60):
    if portfolio():
        if not allow_request(key, maximum, period):
            raise HTTPException(
                429,
                "Portfolio quota reached. Try again after the limit resets.",
                headers={"Retry-After": str(period)},
            )
        return
    try:
        with REDIS.pipeline() as batch:
            key = "aureon:" + key
            count, _ = batch.incr(key).expire(key, period, nx=True).execute()
    except RedisError as exc:
        raise HTTPException(503, "Authentication service is temporarily unavailable") from exc
    if count > maximum:
        raise HTTPException(429, "Request limit reached", headers={"Retry-After": "60"})


def issue_session(db, user_id, response: Response):
    value = secrets.token_urlsafe(48)
    session_id = digest(value)
    db.add(RefreshToken(digest=session_id, user_id=user_id, expires=now() + timedelta(days=7)))
    db.commit()
    response.set_cookie(
        COOKIE,
        value,
        max_age=604800,
        path=COOKIE_PATH,
        httponly=True,
        samesite="strict",
        secure=os.getenv("COOKIE_SECURE", "false") == "true",
    )
    token = jwt.encode(
        {
            "sub": str(user_id),
            "sid": session_id,
            "iss": "aureon",
            "aud": "aureon-api",
            "exp": now() + timedelta(minutes=10),
        },
        SECRET,
        algorithm="HS256",
    )
    return {"access_token": token}


def refresh_record(db, request):
    value = request.cookies.get(COOKIE)
    if value:
        return db.scalar(select(RefreshToken).where(RefreshToken.digest == digest(value)).with_for_update())
    return None


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(BEARER), db=Depends(session)):
    if credentials:
        try:
            token = jwt.decode(
                credentials.credentials,
                SECRET,
                algorithms=["HS256"],
                issuer="aureon",
                audience="aureon-api",
                options={"require": ["exp", "sub"]},
            )
            user_id = int(token["sub"])
            if session_id := token.get("sid"):
                active = db.get(RefreshToken, session_id)
                if not active or active.revoked or active.expires <= now() or active.user_id != user_id:
                    raise HTTPException(401, "Authentication required")
            user = db.get(User, user_id)
            if user:
                return user
        except (jwt.InvalidTokenError, ValueError):
            pass
    raise HTTPException(401, "Authentication required")


def access(db, workspace_id, user, roles=None):
    membership = db.get(Membership, (workspace_id, user.id))
    if not membership:
        raise HTTPException(404, "Workspace not found")
    if roles and membership.role not in roles:
        raise HTTPException(403, "Your role cannot perform this action")
    return membership.role
