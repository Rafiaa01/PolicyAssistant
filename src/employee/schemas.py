from datetime import date

from pydantic import BaseModel


class Employee(BaseModel):
    user_id: str
    name: str
    office: str
    department: str
    employment_type: str
    joining_date: date
    status: str
