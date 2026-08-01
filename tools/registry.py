"""
Tool registry — collects all LangChain tools for the agent.
"""

from langchain_core.tools import BaseTool
from tools.csv_generator import generate_employee_csv
from tools.excel_tool import import_csv_to_excel, open_excel_file
from tools.google_sheets_tool import import_csv_to_google_sheets
from utils.logger import get_logger

logger = get_logger("tools.registry")


def get_all_tools() -> list[BaseTool]:
    """Return all registered tools for the agent."""
    tools = [
        generate_employee_csv,
        import_csv_to_excel,
        open_excel_file,
        import_csv_to_google_sheets,
    ]

    logger.info(f"Registered {len(tools)} tools:")
    for t in tools:
        logger.info(f"  - {t.name}: {t.description[:80]}...")

    return tools


def get_tool_names() -> list[str]:
    """Return the names of all registered tools."""
    return [t.name for t in get_all_tools()]
