from src.employee.employe_service import get_employee


def test_existing_employee():
    employee = get_employee("EMP001")

    assert employee is not None
    assert employee.office == "Karachi"
    assert employee.employment_type == "full_time"


def test_non_existing_employee():
    employee = get_employee("EMP999")

    assert employee is None
