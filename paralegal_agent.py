"""
agent/paralegal_agent.py

LangGraph-based paralegal agent.

Flow:
  fetch_case → draft_messages → send_client_email → send_manager_email → done
"""

import os
from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from tools.monday_tool import get_case_details
from tools.mailjun_tool import send_client_update, send_case_manager_summary


# ─── State ────────────────────────────────────────────────────────────────────

class CaseState(TypedDict):
    item_id: str
    new_status: str
    case_details: dict
    client_message: str
    manager_summary: str
    client_email_sent: bool
    manager_email_sent: bool
    error: str


# ─── LLM ──────────────────────────────────────────────────────────────────────

llm = ChatAnthropic(
    model="claude-sonnet-4-20250514",
    api_key=os.getenv("ANTHROPIC_API_KEY"),
)

PARALEGAL_SYSTEM_PROMPT = """
You are a professional paralegal assistant at a law firm.
Your role is to communicate case updates clearly and professionally.

When writing to clients:
- Use plain, empathetic language — avoid legal jargon
- Be reassuring and informative
- Keep it concise (3–5 sentences)

When writing to case managers:
- Be precise and factual
- Include key case details and what action was taken
- Use professional legal office tone
"""


# ─── Nodes ────────────────────────────────────────────────────────────────────

def fetch_case(state: CaseState) -> CaseState:
    """Layer 2: Pull case data from Monday.com."""
    try:
        details = get_case_details(state["item_id"])
        return {**state, "case_details": details, "error": ""}
    except Exception as e:
        return {**state, "error": str(e)}


def draft_messages(state: CaseState) -> CaseState:
    """Layer 1: Paralegal AI drafts both emails."""
    if state.get("error"):
        return state

    details = state["case_details"]
    new_status = state["new_status"]

    # Build context for the LLM
    case_context = "\n".join(
        f"  {k}: {v}" for k, v in details.items() if v
    )

    # Draft client message
    client_prompt = f"""
Case details:
{case_context}

New status: {new_status}

Write a brief, warm email body (3-5 sentences) to the client updating them 
on their case status. Do not include subject line or greeting — just the body text.
"""
    client_response = llm.invoke([
        SystemMessage(content=PARALEGAL_SYSTEM_PROMPT),
        HumanMessage(content=client_prompt),
    ])

    # Draft manager summary
    manager_prompt = f"""
Case details:
{case_context}

New status: {new_status}

Write a concise internal summary (3-5 sentences) for the case manager explaining
what changed and confirming the client has been notified.
"""
    manager_response = llm.invoke([
        SystemMessage(content=PARALEGAL_SYSTEM_PROMPT),
        HumanMessage(content=manager_prompt),
    ])

    return {
        **state,
        "client_message": client_response.content,
        "manager_summary": manager_response.content,
    }


def send_client_email(state: CaseState) -> CaseState:
    """Layer 3: Email the client their update."""
    if state.get("error"):
        return state

    details = state["case_details"]

    # These column names should match your Monday.com board columns
    client_email = details.get("Client Email", "")
    client_name = details.get("Client Name", "Valued Client")

    if not client_email:
        return {**state, "error": "Client email not found in Monday.com item"}

    try:
        send_client_update(
            client_email=client_email,
            client_name=client_name,
            case_name=details.get("case_name", "Your Case"),
            new_status=state["new_status"],
            message_body=state["client_message"],
        )
        return {**state, "client_email_sent": True}
    except Exception as e:
        return {**state, "error": f"Client email failed: {e}"}


def send_manager_email(state: CaseState) -> CaseState:
    """Layer 3: Email the case manager a summary."""
    if state.get("error"):
        return state

    details = state["case_details"]

    # These column names should match your Monday.com board columns
    manager_email = details.get("Case Manager Email", "")
    manager_name = details.get("Case Manager", "Case Manager")

    if not manager_email:
        return {**state, "error": "Case manager email not found in Monday.com item"}

    try:
        send_case_manager_summary(
            manager_email=manager_email,
            manager_name=manager_name,
            case_name=details.get("case_name", "Unknown Case"),
            new_status=state["new_status"],
            summary=state["manager_summary"],
        )
        return {**state, "manager_email_sent": True}
    except Exception as e:
        return {**state, "error": f"Manager email failed: {e}"}


def should_continue(state: CaseState) -> str:
    if state.get("error"):
        return "error"
    return "continue"


# ─── Graph ────────────────────────────────────────────────────────────────────

def build_graph():
    graph = StateGraph(CaseState)

    graph.add_node("fetch_case", fetch_case)
    graph.add_node("draft_messages", draft_messages)
    graph.add_node("send_client_email", send_client_email)
    graph.add_node("send_manager_email", send_manager_email)

    graph.set_entry_point("fetch_case")

    graph.add_conditional_edges("fetch_case", should_continue, {
        "continue": "draft_messages",
        "error": END,
    })
    graph.add_conditional_edges("draft_messages", should_continue, {
        "continue": "send_client_email",
        "error": END,
    })
    graph.add_conditional_edges("send_client_email", should_continue, {
        "continue": "send_manager_email",
        "error": END,
    })
    graph.add_edge("send_manager_email", END)

    return graph.compile()


paralegal_graph = build_graph()


def run_paralegal_agent(item_id: str, new_status: str) -> CaseState:
    """Entry point: run the full paralegal workflow for one case update."""
    initial_state: CaseState = {
        "item_id": item_id,
        "new_status": new_status,
        "case_details": {},
        "client_message": "",
        "manager_summary": "",
        "client_email_sent": False,
        "manager_email_sent": False,
        "error": "",
    }
    return paralegal_graph.invoke(initial_state)
