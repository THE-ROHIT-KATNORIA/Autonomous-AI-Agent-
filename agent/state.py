"""
Agent State — defines the state schema used by LangGraph's StateGraph.
"""

from typing import Annotated
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """
    State schema for the autonomous agent.

    Attributes:
        messages: Conversation history (managed by LangGraph's add_messages reducer).
    """

    messages: Annotated[list, add_messages]
