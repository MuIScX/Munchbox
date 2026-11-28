import hmac
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt as pyjwt

from app.core.config import settings

bearer_scheme = HTTPBearer()


def create_access_token(payload: dict) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=settings.JWT_EXPIRES_HOURS)
    return pyjwt.encode(
        {**payload, "exp": exp},
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_token(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    try:
        return pyjwt.decode(
            credentials.credentials,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except pyjwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except pyjwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


# ── Password hashing ──────────────────────────────────────────────
# Passwords used to be stored in plain text. New and changed passwords are
# stored as bcrypt hashes; legacy plain-text rows still verify and are
# upgraded to a hash on the next successful login.
import bcrypt as _bcrypt  # noqa: E402


def hash_password(plain: str) -> str:
    return _bcrypt.hashpw(plain.encode("utf-8")[:72], _bcrypt.gensalt()).decode("utf-8")


def is_hashed(stored: str) -> bool:
    return stored.startswith(("$2a$", "$2b$", "$2y$"))


def verify_password(plain: str, stored: str) -> bool:
    if not stored:
        return False
    if is_hashed(stored):
        return _bcrypt.checkpw(plain.encode("utf-8")[:72], stored.encode("utf-8"))
    return hmac.compare_digest(plain, stored)  # legacy plain-text row
