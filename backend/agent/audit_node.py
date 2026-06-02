from __future__ import annotations

from bigquery.logger import fire_and_forget
from agent.state import AgentState


def audit_node(state: AgentState, response_time_ms: int) -> AgentState:
    fire_and_forget(state, response_time_ms)
    return state
