"""Database-backed employee CRUD operations."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Employee
from app.schemas import EmployeeCreate


class DuplicateEmailError(Exception):
    """Raised when an employee email is already in use."""


def _employee_values(data: EmployeeCreate) -> dict[str, object]:
    values = data.model_dump()
    # Use the same case-insensitive email rule as the Stage 1 in-memory API.
    values["email"] = str(data.email).casefold()
    return values


def _commit_or_raise_duplicate(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        sqlstate = getattr(exc.orig, "sqlstate", None) or getattr(exc.orig, "pgcode", None)
        if sqlstate == "23505":  # PostgreSQL unique_violation
            raise DuplicateEmailError from exc
        raise


def create_employee(db: Session, data: EmployeeCreate) -> Employee:
    employee = Employee(**_employee_values(data))
    db.add(employee)
    _commit_or_raise_duplicate(db)
    db.refresh(employee)
    return employee


def list_employees(db: Session, offset: int, limit: int) -> tuple[list[Employee], int]:
    total = db.scalar(select(func.count()).select_from(Employee)) or 0
    statement = select(Employee).order_by(Employee.id).offset(offset).limit(limit)
    employees = list(db.scalars(statement).all())
    return employees, total


def get_employee(db: Session, employee_id: int) -> Employee | None:
    return db.get(Employee, employee_id)


def update_employee(
    db: Session, employee_id: int, data: EmployeeCreate
) -> Employee | None:
    employee = db.get(Employee, employee_id)
    if employee is None:
        return None

    for field, value in _employee_values(data).items():
        setattr(employee, field, value)

    _commit_or_raise_duplicate(db)
    db.refresh(employee)
    return employee


def delete_employee(db: Session, employee_id: int) -> bool:
    employee = db.get(Employee, employee_id)
    if employee is None:
        return False

    db.delete(employee)
    db.commit()
    return True
