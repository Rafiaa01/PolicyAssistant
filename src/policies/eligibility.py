import calendar
from datetime import date


def calculate_completed_years_of_service(
    joining_date: date,
    policy_date: date,
) -> int:
    """Calculate completed years of service on a particular date."""

    if policy_date < joining_date:
        raise ValueError(
            "The policy date cannot be earlier than the employee's joining date."
        )

    completed_years = policy_date.year - joining_date.year

    anniversary_not_reached = (
        policy_date.month,
        policy_date.day,
    ) < (
        joining_date.month,
        joining_date.day,
    )

    if anniversary_not_reached:
        completed_years -= 1

    return completed_years


def calculate_probation_end_date(
    joining_date: date,
    probation_months: int,
) -> date:
    """Calculate the probation end date using calendar months."""

    if probation_months <= 0:
        raise ValueError("Probation months must be greater than zero.")

    total_months = joining_date.year * 12 + joining_date.month - 1 + probation_months

    target_year = total_months // 12
    target_month = total_months % 12 + 1

    last_day = calendar.monthrange(target_year, target_month)[1]
    target_day = min(joining_date.day, last_day)

    return date(target_year, target_month, target_day)


def evaluate_annual_leave_eligibility(
    joining_date: date,
    office: str,
    employment_type: str,
    policy_version: str,
    policy_date: date,
    karachi_addendum_applies: bool = False,
) -> dict:
    """
    Evaluate annual leave entitlement using the applicable
    annual leave policy version and employee details.
    """

    if policy_date < joining_date:
        raise ValueError(
            "The policy date cannot be earlier than the employee's joining date."
        )

    if policy_version not in ("v1", "v2"):
        raise ValueError(f"Unsupported annual leave policy version: {policy_version}")

    if employment_type not in ("full_time", "contract"):
        raise ValueError(f"Unsupported employment type: {employment_type}")

    probation_end_date = calculate_probation_end_date(
        joining_date,
        3,
    )

    on_probation = policy_date < probation_end_date

    if on_probation:
        if policy_version == "v1":
            return {
                "eligible": False,
                "entitlement_days": 0,
                "condition": "No annual leave during probation.",
                "reason": (
                    "The employee is still within the first three months of probation."
                ),
            }

        return {
            "eligible": True,
            "entitlement_days": 5,
            "condition": "Subject to manager approval.",
            "reason": (
                "The policy permits up to five annual leave days during probation."
            ),
        }

    # The five-year entitlement is measured on January 1.
    service_reference_date = date(policy_date.year, 1, 1)

    completed_years = 0

    if service_reference_date >= joining_date:
        completed_years = calculate_completed_years_of_service(
            joining_date,
            service_reference_date,
        )

    long_service = completed_years >= 5

    if policy_version == "v1":
        if employment_type == "contract":
            entitlement_days = 10
        else:
            entitlement_days = 18 if long_service else 14

    else:
        if employment_type == "contract":
            entitlement_days = 12

        elif office.lower() == "karachi" and karachi_addendum_applies:
            entitlement_days = 24 if long_service else 22

        else:
            entitlement_days = 24 if long_service else 20

    return {
        "eligible": True,
        "entitlement_days": entitlement_days,
        "condition": "Normal annual leave entitlement applies.",
        "reason": (
            f"The employee has {completed_years} completed years of service "
            f"on January 1, {policy_date.year}."
        ),
    }
