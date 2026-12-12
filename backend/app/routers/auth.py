from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..models import User
from ..schemas import LoginDto, RegisterDto, TokenDto, UserDto
from ..security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenDto, status_code=status.HTTP_201_CREATED)
async def register(dto: RegisterDto, session: AsyncSession = Depends(get_session)) -> TokenDto:
    exists = await session.scalar(select(User.id).where(func.lower(User.username) == dto.username.lower()))
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT, "Username is already taken")
    user = User(
        username=dto.username,
        display_name=dto.display_name.strip(),
        password_hash=hash_password(dto.password),
    )
    session.add(user)
    await session.commit()
    return TokenDto(access_token=create_access_token(user.id), user=UserDto.model_validate(user))


@router.post("/login", response_model=TokenDto)
async def login(dto: LoginDto, session: AsyncSession = Depends(get_session)) -> TokenDto:
    user = await session.scalar(select(User).where(func.lower(User.username) == dto.username.lower()))
    if user is None or not verify_password(dto.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid username or password")
    return TokenDto(access_token=create_access_token(user.id), user=UserDto.model_validate(user))


@router.get("/me", response_model=UserDto)
async def me(user: User = Depends(get_current_user)) -> User:
    return user
