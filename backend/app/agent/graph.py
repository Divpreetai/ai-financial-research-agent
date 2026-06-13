from langgraph.graph import END, StateGraph

from app.agent.nodes import execution_node, planner_node, report_node, verifier_node
from app.agent.state import AgentState


def route_after_verification(state: AgentState) -> str:
    """
    Routes to 'report' if verified, or back to 'planner' if not.
    """
    if state.get("is_verified"):
        return "report"
    return "planner"


def create_agent_graph():
    """
    Assembles and compiles the StateGraph workflow.
    """
    # Initialize StateGraph with our custom AgentState TypedDict
    workflow = StateGraph(AgentState)

    # 1. Define nodes
    workflow.add_node("planner", planner_node)
    workflow.add_node("execution", execution_node)
    workflow.add_node("verifier", verifier_node)
    workflow.add_node("report", report_node)

    # 2. Configure entry point
    workflow.set_entry_point("planner")

    # 3. Configure static transitions
    workflow.add_edge("planner", "execution")
    workflow.add_edge("execution", "verifier")

    # 4. Configure conditional transitions
    workflow.add_conditional_edges(
        "verifier",
        route_after_verification,
        {
            "report": "report",
            "planner": "planner",
        },
    )

    # 5. Configure exit transition
    workflow.add_edge("report", END)

    # Compile the graph
    return workflow.compile()


# Compiled agent graph instance
agent_graph = create_agent_graph()
