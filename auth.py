import os
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import (
    VerifyMismatchError,
    VerificationError,
    InvalidHashError,
)

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, StrictStr, Field
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import SessionLocal
from models import UserDB


load_dotenv()

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
if not JWT_SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY не задана в .env")

ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)

ALGORITHM = "HS256"

router = APIRouter()
password_hasher = PasswordHasher()

basic_scheme = HTTPBasic(auto_error=False)
bearer_scheme = HTTPBearer(auto_error=False)


class UserRegister(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: StrictStr = Field(min_length=1, max_length=100)
    password: StrictStr = Field(min_length=1)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (
        VerifyMismatchError,
        VerificationError,
        InvalidHashError,
    ):
        return False


def authenticate_user(
    db: Session,
    username: str,
    password: str
):
    user = db.query(UserDB).filter(
        UserDB.username == username
    ).first()

    if user is None:
        return None

    if not verify_password(password, user.password_hash):
        return None

    return user


def create_access_token(user_id: int) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "exp": expires_at,
    }

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=ALGORITHM
    )


def get_current_user(
    basic: HTTPBasicCredentials | None = Depends(basic_scheme),
    bearer: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
):
    db = SessionLocal()

    try:
        if bearer is not None:
            try:
                payload = jwt.decode(
                    bearer.credentials,
                    JWT_SECRET_KEY,
                    algorithms=[ALGORITHM]
                )

                user_id = int(payload["sub"])

            except (jwt.InvalidTokenError, KeyError, ValueError, TypeError):
                raise HTTPException(
                    status_code=401,
                    detail="Недействительный или просроченный токен",
                    headers={"WWW-Authenticate": "Bearer"}
                )

            user = db.query(UserDB).filter(
                UserDB.id == user_id
            ).first()

        elif basic is not None:
            user = authenticate_user(
                db,
                basic.username,
                basic.password
            )

        else:
            raise HTTPException(
                status_code=401,
                detail="Требуется авторизация",
                headers={"WWW-Authenticate": "Basic"}
            )

        if user is None:
            raise HTTPException(
                status_code=401,
                detail="Неверные учетные данные",
                headers={"WWW-Authenticate": "Basic"}
            )

        db.expunge(user)
        return user

    finally:
        db.close()


@router.post("/auth/register", status_code=201)
def register_user(
    data: UserRegister,
    db: Session = Depends(get_db)
):
    existing_user = db.query(UserDB).filter(
        UserDB.username == data.username
    ).first()

    if existing_user is not None:
        raise HTTPException(
            status_code=409,
            detail="Пользователь с таким логином уже существует"
        )

    user = UserDB(
        username=data.username,
        password_hash=password_hasher.hash(data.password),
        role="user"
    )

    db.add(user)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Пользователь с таким логином уже существует"
        )

    return {
        "id": user.id,
        "username": user.username,
        "role": user.role
    }


@router.post("/auth/login")
def login(
    data: UserRegister,
    db: Session = Depends(get_db)
):
    user = authenticate_user(
        db,
        data.username,
        data.password
    )

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Неверные учетные данные"
        )

    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer"
    }


@router.get("/auth/me")
def get_me(
    current_user: UserDB = Depends(get_current_user)
):
    return {
        "id": current_user.id,
        "username": current_user.username,
        "role": current_user.role
    }