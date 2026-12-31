"""Employee CRUD endpoints."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app import crud
from app.database import get_db
from app.schemas import EmployeeCreate, EmployeePage, EmployeeRead, EmployeeUpdate


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/employees", tags=["employees"])


@router.post("", response_model=EmployeeRead, status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate, db: Session = Depends(get_db)
) -> EmployeeRead:
    try:
        employee = crud.create_employee(db, payload)
    except crud.DuplicateEmailError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An employee with this email already exists.",
        ) from None

    logger.info("Created employee_id=%s", employee.id)
    return employee


@router.get("", response_model=EmployeePage)
def get_employees(
    page: int = Query(default=1, ge=1, description="Page number, starting at 1."),
    page_size: int = Query(default=20, ge=1, le=100, description="Results per page."),
    db: Session = Depends(get_db),
) -> EmployeePage:
    employees, total = crud.list_employees(
        db, offset=(page - 1) * page_size, limit=page_size
    )
    return EmployeePage(items=employees, total=total, page=page, page_size=page_size)


@router.get("/{employee_id}", response_model=EmployeeRead)
def get_employee(employee_id: int, db: Session = Depends(get_db)) -> EmployeeRead:
    employee = crud.get_employee(db, employee_id)
    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )
    return employee


@router.put("/{employee_id}", response_model=EmployeeRead)
def update_employee(
    employee_id: int,
    payload: EmployeeUpdate,
    db: Session = Depends(get_db),
) -> EmployeeRead:
    try:
        employee = crud.update_employee(db, employee_id, payload)
    except crud.DuplicateEmailError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An employee with this email already exists.",
        ) from None

    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )

    logger.info("Updated employee_id=%s", employee.id)
    return employee


@router.delete("/{employee_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_employee(employee_id: int, db: Session = Depends(get_db)) -> Response:
    if not crud.delete_employee(db, employee_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )

    logger.info("Deleted employee_id=%s", employee_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
