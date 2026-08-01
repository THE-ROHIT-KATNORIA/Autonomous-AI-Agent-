"""
CSV generator tool — produces realistic employee data using Faker.
"""

import csv
from pathlib import Path
from langchain_core.tools import tool
from faker import Faker
from tenacity import retry, stop_after_attempt, wait_fixed

from config import settings
from utils.logger import get_logger, log_tool_call

logger = get_logger("tools.csv_generator")
fake = Faker()

DEPARTMENTS = [
    "Sales", "Engineering", "Marketing", "Human Resources", "Finance",
    "Operations", "Customer Support", "Legal", "Product", "Design",
    "Data Science", "IT", "Research", "Administration", "Quality Assurance",
]

SALARY_RANGES = {
    "Sales": (55000, 95000),
    "Engineering": (80000, 150000),
    "Marketing": (50000, 90000),
    "Human Resources": (48000, 85000),
    "Finance": (60000, 120000),
    "Operations": (45000, 80000),
    "Customer Support": (38000, 60000),
    "Legal": (70000, 140000),
    "Product": (75000, 130000),
    "Design": (55000, 100000),
    "Data Science": (85000, 155000),
    "IT": (60000, 110000),
    "Research": (65000, 120000),
    "Administration": (40000, 65000),
    "Quality Assurance": (50000, 90000),
}


def _generate_employee_id(index: int) -> str:
    """Generate a formatted employee ID like EMP001."""
    return f"EMP{index:03d}"


def _generate_email(name: str, domain: str = "company.com") -> str:
    """Generate a realistic email from an employee name."""
    parts = name.lower().split()
    if len(parts) >= 2:
        return f"{parts[0]}.{parts[1]}@{domain}"
    return f"{parts[0]}@{domain}"


def _generate_employee_row(index: int) -> dict:
    """Generate a single employee data row."""
    name = fake.name()
    department = fake.random_element(DEPARTMENTS)
    salary_min, salary_max = SALARY_RANGES[department]

    return {
        "Employee ID": _generate_employee_id(index),
        "Name": name,
        "Department": department,
        "Email": _generate_email(name),
        "Salary": fake.random_int(min=salary_min, max=salary_max, step=500),
        "Hire Date": fake.date_between(start_date="-10y", end_date="today").isoformat(),
        "Phone": fake.phone_number(),
    }


@retry(
    stop=stop_after_attempt(settings.MAX_RETRIES),
    wait=wait_fixed(settings.RETRY_DELAY),
    reraise=True,
)
def _write_csv(filepath: Path, num_rows: int) -> str:
    """Write employee CSV data to disk. Retried on failure via tenacity."""
    employees = [_generate_employee_row(i + 1) for i in range(num_rows)]

    fieldnames = [
        "Employee ID", "Name", "Department", "Email",
        "Salary", "Hire Date", "Phone",
    ]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(employees)

    return str(filepath.resolve())


@tool
def generate_employee_csv(num_rows: int = 20, filename: str = "employees.csv") -> str:
    """
    Generate a CSV file containing realistic sample employee data.

    Creates a CSV with columns: Employee ID, Name, Department, Email,
    Salary, Hire Date, and Phone. Uses realistic data generation.

    Args:
        num_rows: Number of employee rows to generate (minimum 20, default 20).
        filename: Name for the output CSV file (default: employees.csv).

    Returns:
        The absolute file path of the generated CSV file.
    """
    log_tool_call("generate_employee_csv", "start")

    num_rows = max(num_rows, 20)
    output_dir = settings.ensure_output_dir()
    filepath = output_dir / filename

    try:
        abs_path = _write_csv(filepath, num_rows)
        log_tool_call("generate_employee_csv", "success", f"Generated {num_rows} rows -> {abs_path}")
        return f"SUCCESS: CSV file generated with {num_rows} employee records at: {abs_path}"
    except Exception as e:
        log_tool_call("generate_employee_csv", "error", str(e))
        return f"FAILED: Could not generate CSV after {settings.MAX_RETRIES} attempts. Error: {e}"
