"""JWT authentication and user management."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings
from app.core.database import get_db

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(user_id: int, username: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=settings.jwt_expiration_hours)
    payload = {"sub": str(user_id), "username": username, "exp": expire}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Returns user dict or None if not authenticated."""
    if not credentials:
        return None
    try:
        payload = jwt.decode(
            credentials.credentials, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        user_id = int(payload.get("sub", 0))
        if user_id == 0:
            return None
    except JWTError:
        return None

    async with get_db() as db:
        cursor = await db.execute(
            "SELECT id, username, email, created_at, settings_json FROM users WHERE id = ?",
            (user_id,),
        )
        row = await cursor.fetchone()
        if not row:
            return None
        return dict(row)


async def require_user(user=Depends(get_current_user)):
    """Require authenticated user."""
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    return user


async def register_user(username: str, email: str, password: str) -> dict:
    """Register a new user."""
    async with get_db() as db:
        # Check existing
        cursor = await db.execute(
            "SELECT id FROM users WHERE username = ? OR email = ?", (username, email)
        )
        if await cursor.fetchone():
            raise HTTPException(status_code=400, detail="Username or email already exists")

        cursor = await db.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, hash_password(password)),
        )
        await db.commit()
        return {"id": cursor.lastrowid, "username": username, "email": email}


async def authenticate_user(email: str, password: str) -> dict:
    """Authenticate user by email and password."""
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT id, username, email, password_hash FROM users WHERE email = ?",
            (email,),
        )
        row = await cursor.fetchone()
        if not row or not verify_password(password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid credentials")
        return {"id": row["id"], "username": row["username"], "email": row["email"]}
