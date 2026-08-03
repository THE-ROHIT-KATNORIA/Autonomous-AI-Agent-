"""
FastAPI Server — Optional REST API endpoint for the autonomous agent.

Run with: uvicorn server:app --reload
"""

import json
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import os
from pathlib import Path

from agent.graph import build_agent, run_agent, stream_agent
from memory.conversation import ConversationManager
from tools.excel_tool import open_excel_file, import_csv_to_excel

# Global state
agent_instance, _ = build_agent() # Build it right away!
conv_manager = ConversationManager()

app = FastAPI(
    title="Autonomous AI Agent API",
    description="REST API for the CSV → Excel → Google Sheets autonomous agent",
    version="1.0.0",
)


class AgentRequest(BaseModel):
    """Request body for the agent endpoint."""

    prompt: str
    thread_id: str | None = None

    class Config:
        json_schema_extra = {
            "example": {
                "prompt": "Create a sample employee CSV and import it into Excel and Google Sheets.",
                "thread_id": None,
            }
        }


class AgentResponse(BaseModel):
    """Response body from the agent endpoint."""

    response: str
    thread_id: str
    status: str


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    agent_ready: bool


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Check if the agent is ready."""
    return HealthResponse(
        status="healthy",
        agent_ready=agent_instance is not None,
    )


@app.post("/agent/run", response_model=AgentResponse)
async def run_agent_endpoint(request: AgentRequest):
    """
    Run the autonomous agent with a natural language prompt.

    The agent will analyze the request, plan the steps, execute tools,
    and return the results.
    """
    if not agent_instance:
        raise HTTPException(status_code=503, detail="Agent not initialized")

    try:
        # Get or create session
        session = conv_manager.get_or_create_session(request.thread_id)
        session.increment()

        # Run the agent
        response = run_agent(agent_instance, request.prompt, session.thread_id)

        return AgentResponse(
            response=response,
            thread_id=session.thread_id,
            status="completed",
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent error: {str(e)}")


@app.get("/sessions")
async def list_sessions():
    """List all conversation sessions."""
    return {"sessions": conv_manager.list_sessions()}


class OpenExcelRequest(BaseModel):
    path: str


@app.post("/open-excel")
async def open_excel_endpoint(request: OpenExcelRequest):
    """
    Endpoint to open a CSV or Excel file in desktop Microsoft Excel.
    If the file is a CSV, it is first converted to a formatted Excel workbook
    and then opened, ensuring a polished presentation.
    """
    file_path = request.path
    
    # Resolve relative URL paths (e.g. /output/file.xlsx or output/file.xlsx)
    if "http" in file_path and "/output/" in file_path:
        file_path = file_path.split("/output/")[-1]
    elif file_path.startswith("/output/"):
        file_path = file_path[8:]
    elif file_path.startswith("output/"):
        file_path = file_path[7:]

    # Resolve to absolute path if not exists as absolute
    if not os.path.exists(file_path):
        local_output_path = os.path.join(os.getcwd(), "output", file_path)
        if os.path.exists(local_output_path):
            file_path = local_output_path
        else:
            raise HTTPException(status_code=404, detail=f"File not found: {request.path}")

    try:
        # Check if it is a CSV file
        if file_path.lower().endswith(".csv"):
            excel_filename = os.path.basename(file_path).replace(".csv", ".xlsx")
            
            # Use import_csv_to_excel tool to convert it to a formatted workbook
            result = import_csv_to_excel.invoke({"csv_path": file_path, "excel_filename": excel_filename})
            if "FAILED:" in result:
                raise HTTPException(status_code=500, detail=result)
            
            # Extract generated file path from success message
            path_part = result.split("saved at:")[-1].strip()
            if ". View:" in path_part:
                file_path = path_part.split(". View:")[0].strip()
            else:
                file_path = path_part

        # Invoke the open_excel_file tool to launch Excel locally
        result = open_excel_file.invoke({"excel_path": file_path})
        if "FAILED:" in result:
            raise HTTPException(status_code=500, detail=result)

        return {"status": "success", "message": result}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to open Excel: {str(e)}")


@app.get("/view-excel/{filename}", response_class=HTMLResponse)
async def view_excel_file(filename: str):
    """
    View an Excel file's contents in the browser as a styled HTML table.
    This gives a Google-Sheets-like experience for locally saved Excel files.
    """
    import pandas as pd

    output_dir = Path(os.getcwd()) / "output"
    file_path = output_dir / filename

    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"File not found: {filename}")

    if not filename.endswith((".xlsx", ".csv")):
        raise HTTPException(status_code=400, detail="Only .xlsx and .csv files are supported")

    try:
        if filename.endswith(".csv"):
            df = pd.read_csv(file_path)
        else:
            df = pd.read_excel(file_path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not read file: {e}")

    # Build HTML table rows
    header_cells = "".join(f"<th>{col}</th>" for col in df.columns)
    body_rows = ""
    for _, row in df.iterrows():
        cells = "".join(f"<td>{val}</td>" for val in row)
        body_rows += f"<tr>{cells}</tr>\n"

    row_count = len(df)
    col_count = len(df.columns)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{filename} — Excel Viewer</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background: #F1F5F9;
            color: #0F172A;
            min-height: 100vh;
            padding: 32px;
            -webkit-font-smoothing: antialiased;
        }}
        .viewer-container {{
            max-width: 1200px;
            margin: 0 auto;
        }}
        .viewer-header {{
            background: #FFFFFF;
            border-radius: 16px;
            padding: 24px 32px;
            margin-bottom: 20px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.04);
            border: 1px solid rgba(226,232,240,0.6);
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 16px;
        }}
        .header-left {{
            display: flex;
            align-items: center;
            gap: 16px;
        }}
        .file-icon {{
            width: 48px;
            height: 48px;
            background: linear-gradient(135deg, #10B981, #059669);
            border-radius: 12px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-size: 1.3rem;
            box-shadow: 0 2px 8px rgba(16,185,129,0.25);
        }}
        .file-info h1 {{
            font-size: 1.15rem;
            font-weight: 600;
            letter-spacing: -0.02em;
        }}
        .file-meta {{
            font-size: 0.8rem;
            color: #64748B;
            margin-top: 3px;
            display: flex;
            gap: 16px;
        }}
        .file-meta span {{
            display: flex;
            align-items: center;
            gap: 5px;
        }}
        .badge {{
            font-size: 0.7rem;
            font-weight: 600;
            padding: 6px 14px;
            border-radius: 999px;
            background: #ECFDF5;
            color: #059669;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }}
        .table-wrapper {{
            background: #FFFFFF;
            border-radius: 16px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.04);
            border: 1px solid rgba(226,232,240,0.6);
            overflow: hidden;
        }}
        .table-scroll {{
            overflow-x: auto;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.88rem;
        }}
        thead th {{
            background: #0F172A;
            color: #FFFFFF;
            padding: 14px 18px;
            text-align: left;
            font-weight: 600;
            font-size: 0.8rem;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            white-space: nowrap;
            position: sticky;
            top: 0;
            z-index: 2;
        }}
        tbody td {{
            padding: 12px 18px;
            border-bottom: 1px solid #F1F5F9;
            white-space: nowrap;
        }}
        tbody tr:hover {{
            background: #F8FAFC;
        }}
        tbody tr:last-child td {{
            border-bottom: none;
        }}
        .table-footer {{
            padding: 14px 20px;
            background: #F8FAFC;
            border-top: 1px solid #F1F5F9;
            font-size: 0.78rem;
            color: #64748B;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .back-link {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            background: #0F172A;
            color: white;
            text-decoration: none;
            padding: 10px 20px;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 500;
            transition: all 0.2s;
        }}
        .back-link:hover {{
            background: #1E293B;
            transform: translateY(-1px);
        }}
        .desktop-launch-btn {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            background: #F59E0B;
            color: white;
            border: none;
            cursor: pointer;
            padding: 10px 20px;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 500;
            transition: all 0.2s;
        }}
        .desktop-launch-btn:hover {{
            background: #D97706;
            transform: translateY(-1px);
        }}
        .desktop-launch-btn:disabled {{
            background: #CBD5E1;
            cursor: not-allowed;
            transform: none;
        }}
    </style>
</head>
<body>
    <div class="viewer-container">
        <div class="viewer-header">
            <div class="header-left">
                <div class="file-icon">
                    <i class="fa-solid fa-file-excel"></i>
                </div>
                <div class="file-info">
                    <h1>{filename}</h1>
                    <div class="file-meta">
                        <span><i class="fa-solid fa-table-cells"></i> {row_count} rows × {col_count} columns</span>
                        <span><i class="fa-solid fa-hard-drive"></i> {file_path.stat().st_size:,} bytes</span>
                    </div>
                </div>
            </div>
            <div style="display: flex; gap: 12px; align-items: center;">
                <button onclick="openInDesktopExcel('{filename}')" class="desktop-launch-btn">
                    <i class="fa-solid fa-desktop"></i> Open in Excel
                </button>
                <span class="badge"><i class="fa-solid fa-circle-check"></i>&nbsp; Saved Locally</span>
            </div>
        </div>
        <div class="table-wrapper">
            <div class="table-scroll">
                <table>
                    <thead><tr>{header_cells}</tr></thead>
                    <tbody>{body_rows}</tbody>
                </table>
            </div>
            <div class="table-footer">
                <span>Showing {row_count} records from <strong>{filename}</strong></span>
                <a href="/" class="back-link"><i class="fa-solid fa-arrow-left"></i> Back to Chat</a>
            </div>
        </div>
    </div>
    <script>
        function openInDesktopExcel(filename) {{
            const btn = document.querySelector('.desktop-launch-btn');
            btn.disabled = true;
            btn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> Launching...';
            
            fetch('/open-excel', {{
                method: 'POST',
                headers: {{
                    'Content-Type': 'application/json'
                }},
                body: JSON.stringify({{ path: filename }})
            }})
            .then(response => {{
                if (!response.ok) {{
                    return response.json().then(err => {{
                        throw new Error(err.detail || 'Failed to open file');
                    }});
                }}
                return response.json();
            }})
            .then(data => {{
                // We do not need an alert, but let's notify the user
                console.log('Opened:', data.message);
            }})
            .catch(err => {{
                console.error('Error opening Excel:', err);
                alert('Error: ' + err.message);
            }})
            .finally(() => {{
                btn.disabled = false;
                btn.innerHTML = '<i class="fa-solid fa-desktop"></i> Open in Excel';
            }});
        }}
    </script>
</body>
</html>"""

    return HTMLResponse(content=html)


@app.websocket("/ws/chat/{thread_id}")
async def websocket_chat(websocket: WebSocket, thread_id: str):
    """WebSocket endpoint for real-time chat streaming."""
    await websocket.accept()
    if not agent_instance:
        await websocket.send_text(json.dumps({"type": "error", "content": "Agent not initialized"}))
        await websocket.close()
        return

    session = conv_manager.get_or_create_session(thread_id)
    
    try:
        while True:
            data = await websocket.receive_text()
            # data is the user's prompt
            if not data.strip():
                continue
                
            session.increment()
            
            # Stream the agent's response
            async for chunk in stream_agent(agent_instance, data, session.thread_id):
                await websocket.send_text(chunk)
                
            # Signal completion of this turn
            await websocket.send_text(json.dumps({"type": "done"}))
            
    except WebSocketDisconnect:
        print(f"WebSocket disconnected: {thread_id}")
    except Exception as e:
        print(f"WebSocket error: {e}")
        try:
            await websocket.send_text(json.dumps({"type": "error", "content": str(e)}))
        except:
            pass


# Mount the output directory
os.makedirs("output", exist_ok=True)
app.mount("/output", StaticFiles(directory="output"), name="output")

# Mount the static directory at the very end so it doesn't shadow API routes
os.makedirs("static", exist_ok=True)
app.mount("/", StaticFiles(directory="static", html=True), name="static")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
