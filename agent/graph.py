"""
Agent graph — explicit LangGraph StateGraph workflow.

Defines the agent as a graph with two nodes:
  - "agent": calls the LLM with tools bound
  - "tools": executes any tool calls the LLM made

Conditional edge routes back to tools when the LLM wants to call
more tools, or to END when it's done reasoning.
"""

from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.memory import MemorySaver
from langchain_ollama import ChatOllama
from langchain_core.messages import SystemMessage

from agent.state import AgentState
from agent.prompts import SYSTEM_PROMPT
from tools.registry import get_all_tools
from config import settings
from utils.logger import get_logger

logger = get_logger("agent.graph")


def build_agent():
    """
    Build and return the compiled LangGraph agent.

    Graph structure:

        [START] --> agent --> should_continue?
                               |           |
                            (tool_calls)  (done)
                               |           |
                             tools        [END]
                               |
                             agent  (loop back)

    Returns a tuple of (compiled_graph, checkpointer).
    """
    logger.info(f"Loading LLM: {settings.OLLAMA_MODEL} via {settings.OLLAMA_BASE_URL}")

    llm_kwargs = {
        "model": settings.OLLAMA_MODEL,
        "base_url": settings.OLLAMA_BASE_URL,
        "temperature": 0,
    }

    if settings.OLLAMA_API_KEY:
        logger.info("Using Ollama Cloud API key for authentication")
        llm_kwargs["client_kwargs"] = {
            "headers": {
                "Authorization": f"Bearer {settings.OLLAMA_API_KEY}"
            }
        }

    llm = ChatOllama(**llm_kwargs)
    tools = get_all_tools()

    # Bind tools to the model so it can generate tool_calls
    model = llm.bind_tools(tools)

    # -- Node definitions --

    def call_model(state: AgentState):
        """LLM reasoning node. Prepends the system prompt on every call."""
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
        response = model.invoke(messages)
        return {"messages": [response]}

    def should_continue(state: AgentState) -> str:
        """Route to 'tools' if the LLM made tool calls, otherwise END."""
        last_message = state["messages"][-1]
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            return "tools"
        return END

    # -- Build the graph --

    graph = StateGraph(AgentState)

    graph.add_node("agent", call_model)
    graph.add_node("tools", ToolNode(tools))

    graph.set_entry_point("agent")
    graph.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")

    db_path = str(settings.ensure_output_dir().parent / "checkpoints.db")
    checkpointer = MemorySaver()
    compiled = graph.compile(checkpointer=checkpointer)

    logger.info(f"Agent graph compiled, checkpoints at: {db_path}")
    return compiled, checkpointer


def run_agent(agent, user_input: str, thread_id: str = "default") -> str:
    """
    Run the agent graph with a user message and return the final response.
    """
    config = {"configurable": {"thread_id": thread_id}}

    result = agent.invoke(
        {"messages": [("user", user_input)]},
        config=config,
    )

    messages = result.get("messages", [])
    if messages:
        return messages[-1].content

    return ""


async def stream_agent(agent, user_input: str, thread_id: str = "default"):
    """
    Asynchronously stream the agent graph execution yielding JSON strings for WebSockets.
    """
    import json
    config = {"configurable": {"thread_id": thread_id}}
    
    try:
        async for event in agent.astream({"messages": [("user", user_input)]}, config=config, stream_mode="updates"):
            for node_name, node_data in event.items():
                messages = node_data.get("messages", [])
                if not messages:
                    continue
                
                if node_name == "agent":
                    # Agent node returns a single message
                    msg = messages[0]
                    if msg.content:
                        yield json.dumps({"type": "message", "content": msg.content})
                    if hasattr(msg, "tool_calls") and msg.tool_calls:
                        for tc in msg.tool_calls:
                            yield json.dumps({"type": "tool_call", "tool": tc["name"], "args": tc["args"]})
                
                elif node_name == "tools":
                    # Tools node can return MULTIPLE messages when tools run in parallel
                    for msg in messages:
                        content = msg.content
                        if len(content) > 500:
                            content = content[:500] + "..."
                        yield json.dumps({"type": "tool_result", "tool": msg.name, "result": content})
                    
    except Exception as e:
        yield json.dumps({"type": "error", "content": str(e)})
        yield json.dumps({"type": "done"})

