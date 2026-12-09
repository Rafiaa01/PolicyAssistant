import json
import logging
from pathlib import Path

from src.employee.schemas import Employee

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]
EMPLOYEE_FILE = BASE_DIR / "data" / "employees.json"


def get_employee(user_id: str) -> Employee | None:
    try:
        with open(EMPLOYEE_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        for record in data["employees"]:
            if record["user_id"] == user_id:
                logger.info("Employee record retrieved: %s", user_id)
                return Employee(**record)

        logger.warning("Employee not found: %s", user_id)
        return None

    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        logger.exception("Failed to read employee records")
        raise
