
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, EmailStr

class UserCreate(BaseModel):
    name: str = Field(min_length=3, max_length=50)
    email: EmailStr
    age: int = Field(gt=18)
    password: str = Field(min_length=8, max_length=100)


class UserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=50)
    email: EmailStr | None = Field(default=None)
    age: int | None = Field(default=None, gt=18)
    password: str | None = Field(default=None, min_length=8, max_length=100)
    role: Literal["user", "admin"] | None = None


class UserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    age: int

    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=8, max_length=100)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"



class PostCreate(BaseModel):
    title: str = Field(min_length=3, max_length=100)
    content: str = Field(min_length=10)

class PostUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=100)
    content: str | None = Field(default=None, min_length=10)


class PostResponse(BaseModel):
    id: int
    title: str
    content: str
    user_id: int
    owner: UserResponse
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)