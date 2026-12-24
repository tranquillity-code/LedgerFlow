from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, SecretStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ledgerflow.database import User, get_db, settings

router = APIRouter(prefix="/api/auth", tags=["用户"])
oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
hasher = PasswordHasher()
dummy_hash = hasher.hash("no-account")


class Registration(BaseModel):
    username: str
    password: SecretStr


class UserRead(BaseModel):
    id: int
    username: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


def add_user(db: Session, username: str, password: str) -> User:
    username = username.strip()
    if not 1 <= len(username) <= 64 or not username.isprintable():
        raise ValueError("用户名需为 1 至 64 个可显示字符")
    if not 8 <= len(password) <= 128 or not password.strip():
        raise ValueError("密码需为 8 至 128 个字符，且不能全为空白")
    user = User(username=username, password_hash=hasher.hash(password))
    db.add(user)
    db.flush()
    return user


@router.post("/register", status_code=201, summary="注册账号")
def register(body: Registration, db: Session = Depends(get_db)) -> UserRead:
    """用户名唯一，密码长度为 8 至 128 个字符。注册后在 Authorize 中登录。"""
    try:
        user = add_user(db, body.username, body.password.get_secret_value())
        db.commit()
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "用户名已存在") from exc
    return UserRead(id=user.id, username=user.username)


def create_token(user_id: int, lifetime: timedelta = timedelta(hours=8)) -> str:
    return jwt.encode(
        {"sub": str(user_id), "exp": datetime.now(timezone.utc) + lifetime},
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )


@router.post("/login", summary="登录并获取访问令牌")
def login(response: Response, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)) -> Token:
    user = db.scalar(select(User).where(User.username == form.username.strip()))
    try:
        hasher.verify(user.password_hash if user else dummy_hash, form.password)
    except VerifyMismatchError:
        raise HTTPException(401, "用户名或密码错误") from None
    if user is None:
        raise HTTPException(401, "用户名或密码错误")
    response.headers["Cache-Control"] = "no-store"
    return Token(access_token=create_token(user.id))


def current_user_id(token: str = Depends(oauth2), db: Session = Depends(get_db)) -> int:
    unauthorized = HTTPException(401, "登录无效或已过期", headers={"WWW-Authenticate": "Bearer"})
    try:
        claims = jwt.decode(
            token, settings.jwt_secret.get_secret_value(), algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise unauthorized from exc
    if db.get(User, user_id) is None:
        raise unauthorized
    return user_id


CurrentUserId = Annotated[int, Depends(current_user_id)]
