"""
Colored console logging.
"""

import logging
import sys
from datetime import datetime, timezone
from colorama import init, Fore, Style

init(autoreset=True)


class ColoredFormatter(logging.Formatter):
    """Formatter that adds color per log level — no emoji, just color."""

    COLORS = {
        logging.DEBUG: Fore.CYAN,
        logging.INFO: Fore.GREEN,
        logging.WARNING: Fore.YELLOW,
        logging.ERROR: Fore.RED,
        logging.CRITICAL: Fore.RED + Style.BRIGHT,
    }

    def format(self, record: logging.LogRecord) -> str:
        color = self.COLORS.get(record.levelno, "")
        timestamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
        return (
            f"{Fore.WHITE}{timestamp} "
            f"{color}[{record.levelname:>8}] "
            f"{color}{record.getMessage()}{Style.RESET_ALL}"
        )


def get_logger(name: str = "agent") -> logging.Logger:
    """Return a logger with colored console output."""
    logger = logging.getLogger(name)

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(ColoredFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)

    return logger


def log_tool_call(tool_name: str, status: str, detail: str = ""):
    """Log a tool invocation with a consistent format."""
    logger = get_logger("agent.tools")
    if status == "start":
        logger.info(f"Calling tool: {tool_name}")
    elif status == "success":
        logger.info(f"Tool {tool_name} completed: {detail}")
    elif status == "error":
        logger.error(f"Tool {tool_name} failed: {detail}")
    elif status == "retry":
        logger.warning(f"Retrying tool {tool_name}: {detail}")
