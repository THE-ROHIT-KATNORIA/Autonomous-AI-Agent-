"""
Google Sheets tool — upload CSV data to a pre-shared Google Sheet via service account.
"""

import os
import csv
from langchain_core.tools import tool
from tenacity import retry, stop_after_attempt, wait_fixed

from config import settings
from utils.logger import get_logger, log_tool_call

logger = get_logger("tools.google_sheets")


@retry(
    stop=stop_after_attempt(settings.MAX_RETRIES),
    wait=wait_fixed(settings.RETRY_DELAY),
    reraise=True,
)
def _upload_to_sheets(csv_path: str, sheet_name: str, creds_path: str) -> tuple[str, int]:
    """Open an existing shared Google Sheet and upload CSV data. Retried via tenacity."""
    import gspread

    gc = gspread.service_account(filename=creds_path)

    logger.info("Reading CSV data...")
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        all_data = list(reader)

    if not all_data:
        raise ValueError("CSV file is empty")

    num_rows = len(all_data) - 1  # exclude header
    num_cols = len(all_data[0])

    # Open the pre-shared Google Sheet instead of creating a new one
    sheet_url = settings.GOOGLE_SHEET_URL
    if not sheet_url:
        raise ValueError(
            "GOOGLE_SHEET_URL is not set in .env. "
            "Please create a Google Sheet, share it with the service account, "
            "and add its URL to .env."
        )

    logger.info(f"Opening shared Google Sheet...")
    spreadsheet = gc.open_by_url(sheet_url)

    # Rename the spreadsheet to the requested name
    spreadsheet.update_title(sheet_name)

    # Use the first worksheet
    worksheet = spreadsheet.sheet1
    worksheet.update_title("Employee Data")

    # Clear any existing data
    worksheet.clear()

    # Resize to fit the data
    worksheet.resize(rows=len(all_data), cols=num_cols)

    logger.info(f"Uploading {num_rows} rows to Google Sheets...")
    worksheet.update(
        values=all_data,
        range_name="A1",
    )

    # Format header row
    worksheet.format("1:1", {
        "backgroundColor": {"red": 0.18, "green": 0.33, "blue": 0.59},
        "textFormat": {
            "bold": True,
            "foregroundColor": {"red": 1, "green": 1, "blue": 1},
            "fontSize": 11,
        },
        "horizontalAlignment": "CENTER",
    })

    # Auto-resize columns
    body = {
        "requests": [
            {
                "autoResizeDimensions": {
                    "dimensions": {
                        "sheetId": worksheet.id,
                        "dimension": "COLUMNS",
                        "startIndex": 0,
                        "endIndex": num_cols,
                    }
                }
            }
        ]
    }
    spreadsheet.batch_update(body)

    return spreadsheet.url, num_rows


@tool
def import_csv_to_google_sheets(
    csv_path: str, sheet_name: str = "Employee Data Import"
) -> str:
    """
    Import CSV data into a Google Sheet using the Google Sheets API.

    Authenticates with a Google service account, opens a pre-shared spreadsheet,
    uploads all CSV data with formatting, and returns the shareable URL.

    Args:
        csv_path: Absolute path to the source CSV file.
        sheet_name: Title for the Google Sheet (default: Employee Data Import).

    Returns:
        The URL of the Google Sheet, or an error message.
    """
    log_tool_call("import_csv_to_google_sheets", "start")

    if not os.path.exists(csv_path):
        return f"FAILED: CSV file not found at: {csv_path}"

    creds_path = settings.GOOGLE_CREDENTIALS_PATH
    if not os.path.exists(creds_path):
        return (
            f"FAILED: Google service account credentials not found at: "
            f"{creds_path}. Please follow the README instructions to set up "
            f"Google Sheets API credentials."
        )

    try:
        sheet_url, num_rows = _upload_to_sheets(csv_path, sheet_name, creds_path)
        log_tool_call("import_csv_to_google_sheets", "success", f"Uploaded {num_rows} rows -> {sheet_url}")
        return f"SUCCESS: Google Sheet updated with {num_rows} employee records. URL: {sheet_url}"
    except ImportError:
        return "FAILED: gspread library is not installed. Run: pip install gspread"
    except ValueError as e:
        return f"FAILED: {e}"
    except Exception as e:
        log_tool_call("import_csv_to_google_sheets", "error", str(e))
        return f"FAILED: Could not import to Google Sheets after {settings.MAX_RETRIES} attempts. Error: {e}"
