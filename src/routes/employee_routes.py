import logging

from fastapi import APIRouter, Depends, HTTPException

from src.auth.api_key import verify_api_key
from src.employee.employe_service import get_employee
from src.employee.schemas import Employee

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/employees", tags=["Employee Management"])


@router.get(
    "/{user_id}",
    response_model=Employee,
    dependencies=[Depends(verify_api_key)]
)
async def get_employee_details(user_id: str):
    employee = get_employee(user_id)

    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")

    logger.info("Employee details requested: %s", user_id)

    return employee
