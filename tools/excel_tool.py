"""
Excel tool — import CSV into an Excel workbook and launch Microsoft Excel.
"""

import os
import subprocess
from pathlib import Path
from langchain_core.tools import tool
from tenacity import retry, stop_after_attempt, wait_fixed

from config import settings
from utils.logger import get_logger, log_tool_call

logger = get_logger("tools.excel")


@retry(
    stop=stop_after_attempt(settings.MAX_RETRIES),
    wait=wait_fixed(settings.RETRY_DELAY),
    reraise=True,
)
def _create_excel_workbook(csv_path: str, excel_path: Path) -> tuple[str, int]:
    """Read CSV and write a formatted Excel workbook. Retried via tenacity."""
    import pandas as pd
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    df = pd.read_csv(csv_path)

    wb = Workbook()
    ws = wb.active
    ws.title = "Employee Data"

    header_font = Font(name="Calibri", bold=True, color="FFFFFF", size=12)
    header_fill = PatternFill(
        start_color="2F5496", end_color="2F5496", fill_type="solid"
    )
    header_alignment = Alignment(horizontal="center", vertical="center")
    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )

    # Write headers
    for col_idx, column_name in enumerate(df.columns, 1):
        cell = ws.cell(row=1, column=col_idx, value=column_name)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        cell.border = thin_border

    # Write data rows
    data_font = Font(name="Calibri", size=11)
    for row_idx, row in enumerate(df.itertuples(index=False), 2):
        for col_idx, value in enumerate(row, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.font = data_font
            cell.border = thin_border
            cell.alignment = Alignment(horizontal="left")

    # Auto-adjust column widths
    for col_idx, column_name in enumerate(df.columns, 1):
        max_length = len(str(column_name))
        for row in ws.iter_rows(
            min_row=2,
            max_row=ws.max_row,
            min_col=col_idx,
            max_col=col_idx,
        ):
            for cell in row:
                if cell.value:
                    max_length = max(max_length, len(str(cell.value)))
        ws.column_dimensions[
            ws.cell(row=1, column=col_idx).column_letter
        ].width = max_length + 4

    ws.freeze_panes = "A2"
    wb.save(str(excel_path))

    return str(excel_path.resolve()), len(df)


def _get_non_locked_path(base_path: Path) -> Path:
    """If the file is locked by another process (e.g., Excel is open), return a versioned name like employees_v1.xlsx."""
    if not base_path.exists():
        return base_path

    try:
        # Check if the file is locked by attempting to open it for appending
        with open(base_path, "a"):
            pass
        return base_path
    except (IOError, PermissionError):
        suffix = base_path.suffix
        stem = base_path.stem
        counter = 1
        while True:
            new_path = base_path.parent / f"{stem}_v{counter}{suffix}"
            if not new_path.exists():
                return new_path
            try:
                with open(new_path, "a"):
                    pass
                return new_path
            except (IOError, PermissionError):
                counter += 1


@tool
def import_csv_to_excel(csv_path: str, excel_filename: str = "employees.xlsx") -> str:
    """
    Import a CSV file into an Excel workbook (.xlsx) with formatting.

    Reads the CSV data, creates a formatted Excel workbook with
    auto-adjusted column widths and header styling, and saves it.

    Args:
        csv_path: Absolute path to the source CSV file.
        excel_filename: Name for the output Excel file (default: employees.xlsx).

    Returns:
        The absolute file path of the saved Excel workbook.
    """
    log_tool_call("import_csv_to_excel", "start")

    if not os.path.exists(csv_path):
        return f"FAILED: CSV file not found at: {csv_path}"

    output_dir = settings.ensure_output_dir()
    excel_path = _get_non_locked_path(output_dir / excel_filename)

    try:
        abs_path, row_count = _create_excel_workbook(csv_path, excel_path)
        log_tool_call("import_csv_to_excel", "success", f"Created workbook with {row_count} rows -> {abs_path}")
        return f"SUCCESS: Excel workbook created with {row_count} rows and saved at: {abs_path}"
    except Exception as e:
        log_tool_call("import_csv_to_excel", "error", str(e))
        return f"FAILED: Could not import CSV to Excel after {settings.MAX_RETRIES} attempts. Error: {e}"


@retry(
    stop=stop_after_attempt(settings.MAX_RETRIES),
    wait=wait_fixed(settings.RETRY_DELAY),
    reraise=True,
)
def _launch_excel(excel_path: str):
    """Open a file in Microsoft Excel or the default application. Retried via tenacity."""
    # On Windows, prioritize PowerShell COM automation to guarantee Excel launches in the foreground user session and stays open
    if os.name == "nt":
        try:
            logger.info(f"Launching Excel via PowerShell COM automation for: {excel_path}")
            win_path = str(Path(excel_path).resolve())
            script_content = f"""
$excel = New-Object -ComObject Excel.Application
$excel.Visible = $true
$excel.UserControl = $true
$excel.Workbooks.Open('{win_path}')
"""
            output_dir = Path(settings.OUTPUT_DIR)
            output_dir.mkdir(parents=True, exist_ok=True)
            script_path = output_dir / "launch_excel.ps1"
            script_path.write_text(script_content, encoding="utf-8")
            
            cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -File "{script_path}"'
            subprocess.Popen(cmd, shell=True)
            return
        except Exception as e:
            logger.warning(f"PowerShell COM launch failed: {e}. Falling back to standard launch.")

        try:
            logger.info(f"Launching Excel via os.startfile for: {excel_path}")
            os.startfile(excel_path)
            return
        except Exception as e:
            logger.warning(f"os.startfile failed: {e}. Falling back to subprocess.")

    # Fallback for non-Windows or if COM fails
    excel_exe = settings.detect_excel_path()
    subprocess.Popen(
        [excel_exe, excel_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


@tool
def open_excel_file(excel_path: str) -> str:
    """
    Open an Excel file in Microsoft Excel on the desktop.

    Launches Microsoft Excel and opens the specified workbook file.
    Works on Windows by using subprocess to start Excel.

    Args:
        excel_path: Absolute path to the Excel file to open.

    Returns:
        Status message indicating whether Excel was launched successfully.
    """
    log_tool_call("open_excel_file", "start")

    if not os.path.exists(excel_path):
        return f"FAILED: Excel file not found at: {excel_path}"

    try:
        _launch_excel(excel_path)
        log_tool_call("open_excel_file", "success", f"Launched Excel with: {excel_path}")
        return f"SUCCESS: Microsoft Excel has been launched and opened the workbook at: {excel_path}"
    except Exception as e:
        log_tool_call("open_excel_file", "error", str(e))
        return f"FAILED: Could not open Excel after {settings.MAX_RETRIES} attempts. Error: {e}"
