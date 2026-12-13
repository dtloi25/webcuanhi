from typing import Literal, Optional

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=5, max_length=160)
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=160)
    password: str = Field(min_length=1, max_length=128)
    remember: bool = True


class ChangePasswordRequest(BaseModel):
    currentPassword: str = Field(min_length=1, max_length=128)
    newPassword: str = Field(min_length=6, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=5, max_length=160)


class ResetPasswordRequest(BaseModel):
    email: str = Field(min_length=5, max_length=160)
    code: str = Field(min_length=4, max_length=64)
    newPassword: str = Field(min_length=6, max_length=128)


class UserPublic(BaseModel):
    id: str
    name: str
    email: str
    role: str = "user"


class AuthResponse(BaseModel):
    user: UserPublic
    token: str


class AdminUserItem(BaseModel):
    id: str
    name: str
    email: str
    role: str
    documentCount: int
    createdAt: int


class UpdateUserRoleRequest(BaseModel):
    role: Literal["user", "admin"]


class DocumentUpdateRequest(BaseModel):
    course: Optional[str] = Field(default=None, min_length=1, max_length=120)
    subject: Optional[str] = Field(default=None, min_length=1, max_length=80)


class DocumentPublic(BaseModel):
    id: str
    course: str
    subject: str
    ownerId: Optional[str] = None
    ownerName: str
    fileName: str
    fileUrl: str
    size: int
    uploadedAt: int
    bundled: bool = False
    canEdit: bool = False
    canDelete: bool = False


class DocumentFilters(BaseModel):
    subjects: list[str]


class DocumentListResponse(BaseModel):
    items: list[DocumentPublic]
    total: int
    page: int
    pageSize: int
    totalPages: int
    filters: DocumentFilters
