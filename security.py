from pwdlib import PasswordHash
import os
import jwt
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from fastapi.security import HTTPBearer
load_dotenv()


password_hash = PasswordHash.recommended()
oauth2_scheme = HTTPBearer()


SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")
ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is missing from .env")

if ALGORITHM not in {"HS256", "HS384", "HS512"}:
    raise RuntimeError("Unsupported JWT algorithm")

def create_access_token(data: dict):
    to_encode = data.copy()

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    to_encode.update({"exp": expire})

    token = jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return token
def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str | None) -> bool:
    # Old users may have no hash stored yet (None) — treat as invalid login
    if not isinstance(hashed_password, (str, bytes)) or not hashed_password:
        return False
    return password_hash.verify(password, hashed_password)

def decode_access_token(token: str):
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )
        return payload

    except jwt.InvalidTokenError:
        return None