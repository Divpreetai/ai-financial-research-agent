import operator
from typing import Annotated, Any, Dict, List, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """
    State definition for the LangGraph agent workflow.
    """

    # Chat message history (accumulates messages via the add_messages reducer)
    messages: Annotated[List[BaseMessage], add_messages]

    # Context attributes
    document_id: str
    company_name: str
    fiscal_year: str

    # Planner State
    plan: str
    current_step: str
    logs: Annotated[List[str], operator.add]

    # Extracted data and analysis results
    extracted_financials: Dict[
        str, Any
    ]  # Statement type -> structured key/value metrics
    ratios: Dict[str, float]  # Computed ratios (P/E, ROE, etc.)
    final_report: str  # Final Markdown report output

    # Verification State
    is_verified: bool
    verification_feedback: str
