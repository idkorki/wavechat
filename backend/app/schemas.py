from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RegisterDto(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_.]+$")
    display_name: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=6, max_length=128)


class LoginDto(BaseModel):
    username: str
    password: str


class UserDto(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str


class TokenDto(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserDto


class CreateRoomDto(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=256)


class RoomDto(BaseModel):
    id: int
    name: str
    description: str | None
    created_at: datetime
    members_count: int
    is_member: bool
    unread_count: int = 0
    last_message: "MessageDto | None" = None


class MessageDto(BaseModel):
    id: int
    room_id: int
    author: UserDto
    text: str
    client_id: str | None = None
    created_at: datetime


class SendMessageDto(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    client_id: str | None = Field(default=None, max_length=64)


class ReadDto(BaseModel):
    message_id: int


RoomDto.model_rebuild()
