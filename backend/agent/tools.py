"""Agentic calculator phase: Claude inspects the question + patient record and decides
which clinical calculators to invoke (real tool-use loop), executes them deterministically,
and returns the computed results. Runs before answer generation so the values can be cited
in the streamed answer and surfaced as calculation cards."""
from __future__ import annotations

import json
import logging
from typing import Dict, List, Optional

from services.calculators import TOOL_SPECS, dispatch
from services.llm import llm_service
from services.mcp_client import call_mcp_tool, list_mcp_tools, mcp_tool_names

logger = logging.getLogger(__name__)

_SYSTEM = (
    "You are CareIQ's clinical tool agent. Given a clinician's question and the patient's "
    "structured record, call the provided tools ONLY when warranted: calculators for a "
    "computable clinical score / kidney function / renal dosing, and the FDA drug-label "
    "tool for medication-safety, interaction, or appropriateness questions. Read input "
    "values from the patient record (creatinine, age, sex, weight, medications, conditions). "
    "If no tool is warranted, reply with no tool calls. Do not write prose — only decide on "
    "and issue tool calls."
)


def run_tool_phase(query: str, patient: Optional[Dict], user_role: str, max_iters: int = 3) -> List[Dict]:
    """Return a list of {name, inputs, result, detail} for any calculators Claude invoked.
    Best-effort: returns [] on any error or when no patient/LLM is available."""
    if not llm_service.available or not patient:
        return []
    try:
        client = llm_service._client
        # Local calculators + tools discovered from MCP servers (FDA, etc.).
        mcp_specs = list_mcp_tools()
        mcp_names = mcp_tool_names()
        tools = TOOL_SPECS + mcp_specs
        messages = [
            {
                "role": "user",
                "content": f"Question: {query}\n\nPatient record:\n{json.dumps(patient, default=str)}",
            }
        ]
        calculations: List[Dict] = []
        for _ in range(max_iters):
            resp = client.messages.create(
                model=llm_service.model,
                max_tokens=600,
                system=_SYSTEM,
                tools=tools,
                messages=messages,
            )
            tool_uses = [b for b in resp.content if getattr(b, "type", "") == "tool_use"]
            if not tool_uses:
                break
            messages.append({"role": "assistant", "content": resp.content})
            results = []
            for tool_use in tool_uses:
                tool_input = dict(tool_use.input)
                if tool_use.name in mcp_names:
                    # Route through the MCP protocol to the external server.
                    text = call_mcp_tool(tool_use.name, tool_input)
                    headline, _, body = text.partition("\n")
                    calculations.append(
                        {
                            "name": tool_use.name,
                            "inputs": tool_input,
                            "result": headline or text[:160],
                            "detail": body or None,
                            "source": "MCP: careiq-fda",
                        }
                    )
                    results.append({"type": "tool_result", "tool_use_id": tool_use.id, "content": text})
                else:
                    out = dispatch(tool_use.name, tool_input)
                    calculations.append(
                        {
                            "name": tool_use.name,
                            "inputs": tool_input,
                            "result": out.get("result", ""),
                            "detail": out.get("detail"),
                            "source": None,
                        }
                    )
                    results.append(
                        {"type": "tool_result", "tool_use_id": tool_use.id, "content": out.get("result", "")}
                    )
            messages.append({"role": "user", "content": results})
            if resp.stop_reason != "tool_use":
                break
        return calculations
    except Exception as exc:  # pragma: no cover - best effort
        logger.warning("tool_phase_skipped %s", exc)
        return []
