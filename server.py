"""
FastAPI Server — Optional REST API endpoint for the autonomous agent.

Run with: uvicorn server:app --reload
"""

import json
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import os

from agent.graph import build_agent, run_agent, stream_agent
from memory.conversation import ConversationManager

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


# Mount the static directory at the very end so it doesn't shadow API routes
os.makedirs("static", exist_ok=True)
app.mount("/", StaticFiles(directory="static", html=True), name="static")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
