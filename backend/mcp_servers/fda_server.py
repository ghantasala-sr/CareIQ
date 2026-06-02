"""CareIQ FDA MCP server.

A standalone Model Context Protocol server exposing live FDA drug-label data
(openFDA, public, no key). Any MCP-aware agent can discover and call these tools;
CareIQ's backend connects to it as an MCP client during the agentic tool phase.

Run standalone:  python -m mcp_servers.fda_server   (stdio transport)
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("careiq-fda")

_OPENFDA = "https://api.fda.gov/drug/label.json"


def _first(record: dict, field: str, limit: int = 600) -> str:
    value = record.get(field)
    if isinstance(value, list) and value:
        return str(value[0])[:limit].strip()
    return ""


@mcp.tool()
def fda_drug_lookup(drug_name: str) -> str:
    """Look up the CURRENT FDA drug label for a medication — indications, warnings,
    and drug-drug interactions, with the label's effective date. Use this for
    medication-safety, interaction, or 'is this drug appropriate' questions so the
    answer reflects live FDA labeling rather than static notes."""
    term = urllib.parse.quote(drug_name.strip().lower())
    url = f"{_OPENFDA}?search=openfda.generic_name:{term}+OR+openfda.brand_name:{term}&limit=1"
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            data = json.load(response)
        record = data["results"][0]
        date = record.get("effective_time", "unknown")
        if len(date) == 8:
            date = f"{date[:4]}-{date[4:6]}-{date[6:]}"
        brand = (record.get("openfda", {}).get("brand_name", [drug_name]) or [drug_name])[0]
        headline = f"FDA label · {drug_name} (labeled product: {brand}) · updated {date}"
        indications = _first(record, "indications_and_usage")
        warnings = _first(record, "boxed_warning") or _first(record, "warnings_and_cautions") or _first(record, "warnings")
        interactions = _first(record, "drug_interactions")
        body = (
            f"Indications: {indications or 'n/a'}\n"
            f"Warnings: {warnings or 'n/a'}\n"
            f"Drug interactions: {interactions or 'n/a'}\n"
            f"Source: openFDA drug label (api.fda.gov), effective {date}."
        )
        return f"{headline}\n{body}"
    except Exception as exc:  # noqa: BLE001 - return as tool text, never raise
        return f"FDA label · {drug_name} · no label found ({exc})."


if __name__ == "__main__":
    mcp.run()
