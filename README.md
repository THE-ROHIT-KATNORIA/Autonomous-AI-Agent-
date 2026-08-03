# Autonomous AI Agent for Spreadsheet Integration

An autonomous AI agent built with LangGraph, LangChain, and Ollama that automates the generation of employee data and synchronizes it across CSV, Microsoft Excel, and Google Sheets formats. The system is exposed via a FastAPI server and features a web-based portal.

## Features

- **Autonomous Execution**: Plans and runs multi-step workflows based on natural language instructions.
- **Dynamic Tool Selection**: Decides dynamically which tools to use for CSV generation, Excel integration, and Google Sheets uploads.
- **State and Session Memory**: Retains conversation history across multiple turns using LangGraph checkpoints and SQLite.
- **REST API & Web UI**: Serves a clean web interface and programmatic REST endpoints.
- **Robust Error Handling**: Configured with automatic tool execution retries and structured logging.

## Architecture

The agent receives a prompt through the FastAPI server or WebSocket connection. The LangGraph ReAct model decides which sequential tools to invoke:

1. **CSV Generator**: Uses Faker to generate structured employee datasets.
2. **Excel Integration**: Converts the generated CSV into a formatted Excel workbook (.xlsx) and opens Microsoft Excel.
3. **Google Sheets Integration**: Authenticates via Google API credentials to upload and format the data on Google Sheets.

## Prerequisites

- Python 3.11 or higher
- Ollama (running locally or accessible via a configured cloud endpoint)
- Microsoft Excel (installed locally for desktop integration on Windows)
- Google Cloud Project with Sheets and Drive APIs enabled

## Installation and Setup

### 1. Clone the Repository and Install Dependencies

```bash
cd multifeatureagent
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure the Environment

Copy the example environment file and update it with your settings:

```bash
copy .env.example .env
```

Ensure the `.env` file contains your Ollama configuration and Google Sheets parameters:

```env
OLLAMA_MODEL=qwen3.5:9b
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_API_KEY=

GOOGLE_CREDENTIALS_PATH=credentials/service_account.json
GOOGLE_SHEET_URL=

OUTPUT_DIR=output
LOG_LEVEL=INFO
MAX_RETRIES=3
RETRY_DELAY=2
```

### 3. Google Sheets API Credentials

1. Create a project in the Google Cloud Console.
2. Enable the Google Sheets API and Google Drive API.
3. Go to Credentials and create a Service Account with the Editor role.
4. Generate a new JSON key for the Service Account.
5. Save the downloaded JSON file to `credentials/service_account.json`.
6. Share your target Google Sheet with the Service Account email address (`client_email` found in the JSON file) to grant write access.

## Running the Application

### Start the FastAPI Server

Activate the virtual environment and run the server:

```bash
.\venv\Scripts\Activate.ps1
python server.py
```

Alternatively, run with Uvicorn auto-reload enabled:

```bash
uvicorn server:app --reload
```

### Accessing the Web Portal

Once the server is running, navigate to:

- Web Portal: <http://localhost:8000/>
- API Documentation (Swagger): <http://localhost:127.0.0.1:8000/docs>

## API Endpoints

- **GET /health**: Returns the health status and check of the agent initialization.
- **POST /agent/run**: Executes the agent synchronously.
  - Payload: `{"prompt": "Generate 25 employees and upload to Google Sheets", "thread_id": "session-1"}`
- **GET /sessions**: Returns all active conversation sessions.
- **WS /ws/chat/{thread_id}**: WebSocket endpoint for streaming agent status and responses in real-time.

## Project Structure

```
multifeatureagent/
├── server.py               # FastAPI server and static file mount
├── config.py               # Application configuration and .env parser
├── requirements.txt        # Python dependency list
├── .env.example            # Environment variable template
│
├── agent/                  # LangGraph agent implementation
│   ├── graph.py            # Agent compilation and ReAct graph definition
│   ├── prompts.py          # System prompt template
│   └── state.py            # Agent state schema
│
├── tools/                  # Custom tools for the agent
│   ├── registry.py         # Tool registry and auto-discovery
│   ├── csv_generator.py    # Faker-based employee CSV generator
│   ├── excel_tool.py       # Excel formatter and desktop launcher
│   └── google_sheets_tool.py # Google Sheets uploader
│
├── memory/                 # Session history persistence
│   └── conversation.py     # Thread and conversation manager
│
├── utils/                  # Shared utilities
│   └── logger.py           # Standard logging setup
│
├── credentials/            # Google Cloud credentials directory
│
└── output/                 # Generated files output directory
```

## Configuration Options

| Variable | Default Value | Description |
| :--- | :--- | :--- |
| `OLLAMA_MODEL` | `qwen3.5:9b` | Ollama model name to use |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Base URL of the Ollama server |
| `GOOGLE_CREDENTIALS_PATH` | `credentials/service_account.json` | Path to Google API credentials |
| `OUTPUT_DIR` | `output` | Directory where generated CSV/Excel files are saved |
| `EXCEL_PATH` | Auto-detected | Path to the local Excel application |
| `LOG_LEVEL` | `INFO` | Console log level threshold |
| `MAX_RETRIES` | `3` | Maximum retry count for tool executions |
| `RETRY_DELAY` | `2` | Seconds delay between tool retries |

## Troubleshooting

- **WinError 10013**: Occurs when port 8000 is already in use by another process. Terminate the process using that port, or adjust the port argument in uvicorn.
- **ModuleNotFoundError**: Ensure the virtual environment is active before starting the server.
- **Google Sheets Authorization Failed**: Verify that the service account key file is in the credentials folder and matches the configured path. Also ensure the spreadsheet has been shared with the service account email.

## License

This project is licensed under the MIT License.

<http://localhost:8000/>
python server.py
