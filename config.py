"""
Configuration module — loads settings from .env file with sensible defaults.
Think of this file as the "Settings Menu" for the entire project.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# This line finds your .env file and loads all the passwords and settings inside it into memory.
# Without this line, the code wouldn't know your .env file exists!
load_dotenv(Path(__file__).parent / ".env")


class Settings:
    """
    This class holds all the settings. 
    It checks the .env file first (using os.getenv). 
    If a setting is missing from the .env file, it provides a safe "default" value.
    """

    # --- OLLAMA AI SETTINGS ---
    # Which AI model to use. Defaults to "qwen3.5:9b" if not specified in .env
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen3.5:9b")
    # Where Ollama is running. Defaults to your local machine.
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    # API key for Ollama (usually empty for local use)
    OLLAMA_API_KEY: str = os.getenv("OLLAMA_API_KEY", "")

    # --- GOOGLE SHEETS SETTINGS ---
    # Where to find your Google Service Account JSON file. 
    # By default it looks in the "credentials" folder.
    GOOGLE_CREDENTIALS_PATH: str = os.getenv(
        "GOOGLE_CREDENTIALS_PATH",
        str(Path(__file__).parent / "credentials" / "service_account.json"),
    )
    # URL of a pre-shared Google Sheet the agent writes into.
    GOOGLE_SHEET_URL: str = os.getenv("GOOGLE_SHEET_URL", "")

    # --- FOLDER SETTINGS ---
    # Where the agent should save files it creates. Defaults to a folder called "output".
    OUTPUT_DIR: str = os.getenv("OUTPUT_DIR", str(Path(__file__).parent / "output"))

    # --- EXCEL SETTINGS ---
    # If you put an EXCEL_PATH in your .env file, it will be loaded here.
    # Otherwise, it stays blank ("") and the auto-detect function below will try to find it.
    EXCEL_PATH: str = os.getenv("EXCEL_PATH", "")

    # --- LOGGING SETTINGS ---
    # Controls how much text prints to the screen. "INFO" is normal. "DEBUG" prints everything.
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # --- AGENT BEHAVIOR SETTINGS ---
    # How many times the agent should retry if a tool fails. Note the `int()` converts the text to a number.
    MAX_RETRIES: int = int(os.getenv("MAX_RETRIES", "3"))
    # How long the agent waits between retries (in seconds).
    RETRY_DELAY: int = int(os.getenv("RETRY_DELAY", "2"))

    @classmethod
    def ensure_output_dir(cls) -> Path:
        """
        This helper function just makes sure the "output" folder actually exists 
        before the agent tries to save a file there, preventing crash errors.
        """
        output = Path(cls.OUTPUT_DIR)
        output.mkdir(parents=True, exist_ok=True)
        return output

    @classmethod
    def detect_excel_path(cls) -> str:
        """
        Auto-detect Microsoft Excel path on Windows.
        """
        # STEP 1: Check if the user already set a custom path in their .env file.
        # If they did, we stop here and just use their path!
        if cls.EXCEL_PATH:
            return cls.EXCEL_PATH

        # STEP 2: If no custom path is set, we guess where Excel might be installed on Windows.
        possible_paths = [
            r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE",
            r"C:\Program Files (x86)\Microsoft Office\root\Office16\EXCEL.EXE",
            r"C:\Program Files\Microsoft Office\root\Office15\EXCEL.EXE",
            r"C:\Program Files (x86)\Microsoft Office\root\Office15\EXCEL.EXE",
            r"C:\Program Files\Microsoft Office 15\root\office15\EXCEL.EXE",
            r"C:\Program Files\Microsoft Office\Office16\EXCEL.EXE",
            r"C:\Program Files\Microsoft Office\Office15\EXCEL.EXE",
        ]

        # Check every path in the list above...
        for path in possible_paths:
            if os.path.exists(path):
                return path # ...and if we find it, use it!

        # STEP 3: Fallback. If we still can't find it, we just return "excel" 
        # and hope the computer's PATH knows where it is.
        return "excel"


# This creates the final settings object that other files will import and use.
settings = Settings()
