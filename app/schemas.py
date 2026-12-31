"""Pydantic models define and validate the API's request and response data."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class EmployeeCreate(BaseModel):
    """Fields required when creating an employee."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    department: str = Field(min_length=1, max_length=100)
    salary: float = Field(ge=0, le=1_000_000_000)


class EmployeeUpdate(EmployeeCreate):
    """PUT is a full replacement, so every editable field is required."""


class EmployeeRead(BaseModel):
    """Fields returned to API clients."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    department: str
    salary: float
    created_at: datetime
    updated_at: datetime


class EmployeePage(BaseModel):
    """Paginated employee results and their position in the full result set."""

    items: list[EmployeeRead]
    total: int
    page: int
    page_size: int
