from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from .config import SECRET_KEY, SESSION_HOURS
from .db import get_db
from .models import User

COOKIE = "mri_session"


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def check_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except ValueError:
        return False


def make_token(user_id: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)
    return jwt.encode({"sub": str(user_id), "exp": exp}, SECRET_KEY, algorithm="HS256")


def current_user(mri_session: str | None = Cookie(default=None), db: Session = Depends(get_db)) -> User:
    if not mri_session:
        raise HTTPException(401, "Not signed in")
    try:
        uid = int(jwt.decode(mri_session, SECRET_KEY, algorithms=["HS256"])["sub"])
    except Exception:
        raise HTTPException(401, "Session expired")
    user = db.get(User, uid)
    if not user:
        raise HTTPException(401, "Not signed in")
    return user
