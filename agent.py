import os
import json
import requests
from kiteconnect import KiteConnect
from dotenv import load_dotenv

load_dotenv()

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3.5:latest"

kite = KiteConnect(api_key=os.environ["KITE_API_KEY"])
kite.set_access_token(os.environ["KITE_ACCESS_TOKEN"])


# ---------- EQUITY TOOLS ----------

def get_holdings() -> str:
    """Fetch current equity holdings with P&L."""
    holdings = kite.holdings()
    result = []
    for h in holdings:
        avg = h["average_price"]
        last = h["last_price"]
        qty = h["quantity"]
        pnl_pct = ((last - avg) / avg * 100) if avg else 0
        result.append({
            "symbol": h["tradingsymbol"],
            "quantity": qty,
            "avg_price": round(avg, 2),
            "last_price": round(last, 2),
            "current_value": round(last * qty, 2),
            "pnl": round(h["pnl"], 2),
            "pnl_percent": round(pnl_pct, 2),
            "day_change_percent": round(h["day_change_percentage"], 2),
        })
    return json.dumps(result, indent=2)


def get_portfolio_summary() -> str:
    """Get total invested, current value, and overall P&L for equity."""
    holdings = kite.holdings()
    invested = sum(h["average_price"] * h["quantity"] for h in holdings)
    current = sum(h["last_price"] * h["quantity"] for h in holdings)
    total_pnl = current - invested
    pnl_pct = (total_pnl / invested * 100) if invested else 0
    today_change = sum(h["day_change"] * h["quantity"] for h in holdings)

    return json.dumps({
        "asset_type": "equity",
        "total_invested": round(invested, 2),
        "current_value": round(current, 2),
        "total_pnl": round(total_pnl, 2),
        "total_pnl_percent": round(pnl_pct, 2),
        "today_change_rupees": round(today_change, 2),
        "num_holdings": len(holdings),
    }, indent=2)


def get_top_movers(direction: str = "both") -> str:
    """Get today's biggest movers in the equity portfolio.
    direction: 'gainers', 'losers', or 'both'
    """
    holdings = kite.holdings()
    sorted_h = sorted(holdings, key=lambda h: h["day_change_percentage"], reverse=True)

    result = {}
    if direction in ("gainers", "both"):
        result["top_gainers"] = [
            {"symbol": h["tradingsymbol"], "change_percent": round(h["day_change_percentage"], 2)}
            for h in sorted_h[:3]
            if h["day_change_percentage"] > 0
        ]
    if direction in ("losers", "both"):
        result["top_losers"] = [
            {"symbol": h["tradingsymbol"], "change_percent": round(h["day_change_percentage"], 2)}
            for h in reversed(sorted_h[-3:])
            if h["day_change_percentage"] < 0
        ]
    return json.dumps(result, indent=2)


# ---------- MUTUAL FUND TOOLS (Story 1) ----------

def get_mf_holdings() -> str:
    """Fetch all mutual fund holdings with units, NAV, value, and P&L."""
    holdings = kite.mf_holdings()
    result = []
    for h in holdings:
        avg_nav = h.get("average_price", 0)
        last_nav = h.get("last_price", 0)
        units = h.get("quantity", 0)
        current_val = last_nav * units
        invested_val = avg_nav * units
        pnl = current_val - invested_val
        pnl_pct = (pnl / invested_val * 100) if invested_val else 0
        result.append({
            "scheme_name": h.get("fund", h.get("tradingsymbol", "")),
            "folio": h.get("folio", ""),
            "units": round(units, 4),
            "avg_nav": round(avg_nav, 4),
            "current_nav": round(last_nav, 4),
            "invested_value": round(invested_val, 2),
            "current_value": round(current_val, 2),
            "pnl": round(pnl, 2),
            "pnl_percent": round(pnl_pct, 2),
        })
    return json.dumps(result, indent=2)


def get_mf_summary() -> str:
    """Get mutual fund portfolio totals: invested, current value, overall P&L, and category breakdown."""
    holdings = kite.mf_holdings()

    total_invested = 0
    total_current = 0
    category_map: dict[str, dict] = {}

    for h in holdings:
        avg_nav = h.get("average_price", 0)
        last_nav = h.get("last_price", 0)
        units = h.get("quantity", 0)
        invested = avg_nav * units
        current = last_nav * units

        total_invested += invested
        total_current += current

        # Zerodha doesn't expose category directly; group by fund house prefix
        scheme = h.get("fund", h.get("tradingsymbol", "Unknown"))
        fund_house = scheme.split(" ")[0] if scheme else "Unknown"
        if fund_house not in category_map:
            category_map[fund_house] = {"invested": 0, "current": 0, "schemes": 0}
        category_map[fund_house]["invested"] += invested
        category_map[fund_house]["current"] += current
        category_map[fund_house]["schemes"] += 1

    total_pnl = total_current - total_invested
    pnl_pct = (total_pnl / total_invested * 100) if total_invested else 0

    return json.dumps({
        "asset_type": "mutual_funds",
        "total_invested": round(total_invested, 2),
        "current_value": round(total_current, 2),
        "total_pnl": round(total_pnl, 2),
        "total_pnl_percent": round(pnl_pct, 2),
        "num_schemes": len(holdings),
        "by_fund_house": {
            k: {
                "invested": round(v["invested"], 2),
                "current": round(v["current"], 2),
                "pnl": round(v["current"] - v["invested"], 2),
                "schemes": v["schemes"],
            }
            for k, v in sorted(category_map.items(), key=lambda x: x[1]["current"], reverse=True)
        },
    }, indent=2)


def get_mf_sips() -> str:
    """Get all active SIPs with instalment amount, frequency, and next instalment date."""
    sips = kite.mf_sips()
    result = []
    for s in sips:
        if s.get("status", "").lower() != "active":
            continue
        result.append({
            "scheme_name": s.get("fund", s.get("tradingsymbol", "")),
            "sip_id": s.get("sip_id", ""),
            "instalment_amount": s.get("instalment_amount", 0),
            "frequency": s.get("frequency", ""),
            "next_instalment": s.get("next_instalment", ""),
            "pending_instalments": s.get("pending_instalments", ""),
            "completed_instalments": s.get("completed_instalments", 0),
        })

    monthly_outflow = sum(
        s["instalment_amount"] for s in result if s["frequency"].lower() == "monthly"
    )

    return json.dumps({
        "active_sips": result,
        "total_active": len(result),
        "monthly_outflow": round(monthly_outflow, 2),
    }, indent=2)


# ---------- COMBINED VIEW (Story 3) ----------

def get_combined_summary() -> str:
    """Unified view of total wealth across equity and mutual funds with asset allocation."""
    equity = kite.holdings()
    mf = kite.mf_holdings()

    eq_invested = sum(h["average_price"] * h["quantity"] for h in equity)
    eq_current = sum(h["last_price"] * h["quantity"] for h in equity)

    mf_invested = sum(h.get("average_price", 0) * h.get("quantity", 0) for h in mf)
    mf_current = sum(h.get("last_price", 0) * h.get("quantity", 0) for h in mf)

    total_invested = eq_invested + mf_invested
    total_current = eq_current + mf_current
    total_pnl = total_current - total_invested
    total_pnl_pct = (total_pnl / total_invested * 100) if total_invested else 0

    eq_pct = (eq_current / total_current * 100) if total_current else 0
    mf_pct = (mf_current / total_current * 100) if total_current else 0

    return json.dumps({
        "total_invested": round(total_invested, 2),
        "total_current_value": round(total_current, 2),
        "total_pnl": round(total_pnl, 2),
        "total_pnl_percent": round(total_pnl_pct, 2),
        "asset_allocation": {
            "equity": {
                "current_value": round(eq_current, 2),
                "allocation_percent": round(eq_pct, 1),
                "pnl": round(eq_current - eq_invested, 2),
                "num_stocks": len(equity),
            },
            "mutual_funds": {
                "current_value": round(mf_current, 2),
                "allocation_percent": round(mf_pct, 1),
                "pnl": round(mf_current - mf_invested, 2),
                "num_schemes": len(mf),
            },
        },
    }, indent=2)


# ---------- TOOL DEFINITIONS (Story 2) ----------

tools = [
    {
        "type": "function",
        "function": {
            "name": "get_holdings",
            "description": "Fetch all current equity (stock) holdings with individual P&L per stock",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_portfolio_summary",
            "description": "Get overall equity portfolio totals: invested amount, current value, total P&L, and today's rupee change",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_top_movers",
            "description": "Get today's biggest equity gainers or losers in the portfolio",
            "parameters": {
                "type": "object",
                "properties": {
                    "direction": {
                        "type": "string",
                        "enum": ["gainers", "losers", "both"],
                        "description": "Which movers to return",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_mf_holdings",
            "description": "Fetch all mutual fund holdings with units, NAV, current value, and P&L per scheme",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_mf_summary",
            "description": "Get mutual fund portfolio totals: invested, current value, overall P&L, and breakdown by fund house",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_mf_sips",
            "description": "Get all active SIPs with instalment amounts, frequency, and next instalment dates",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_combined_summary",
            "description": "Get unified total wealth view across both equity and mutual funds, including asset allocation percentages",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

tool_map = {
    "get_holdings": get_holdings,
    "get_portfolio_summary": get_portfolio_summary,
    "get_top_movers": get_top_movers,
    "get_mf_holdings": get_mf_holdings,
    "get_mf_summary": get_mf_summary,
    "get_mf_sips": get_mf_sips,
    "get_combined_summary": get_combined_summary,
}


# ---------- AGENT LOOP ----------

def run_agent(goal: str):
    messages = [
        {
            "role": "system",
            "content": (
                "You are a personal portfolio assistant for an Indian investor. "
                "You have tools to fetch equity holdings, mutual fund holdings, SIPs, and combined wealth data from Zerodha. "
                "When asked for a briefing, call the relevant tools to gather data, then write a concise plain-English summary. "
                "Structure your response in clear sections: Overall Wealth, Equity, Mutual Funds, SIPs (if relevant). "
                "No hype, no investment advice, no emojis. Just facts and numbers. "
                "Format rupee amounts in Indian style (e.g., ₹1,23,456). "
                "Flag any equity stock down more than 3% today as worth attention. "
                "For mutual funds, highlight any scheme with overall P&L worse than -5%."
            ),
        },
        {"role": "user", "content": goal},
    ]

    while True:
        response = requests.post(
            OLLAMA_URL,
            json={"model": MODEL, "messages": messages, "tools": tools, "stream": False},
        )
        response.raise_for_status()
        data = response.json()

        msg = data["message"]
        messages.append(msg)

        tool_calls = msg.get("tool_calls")
        if not tool_calls:
            print("\n--- Portfolio Brief ---\n")
            print(msg["content"])
            return

        for call in tool_calls:
            name = call["function"]["name"]
            args = call["function"].get("arguments") or {}
            if isinstance(args, str):
                args = json.loads(args)
            print(f"[tool] {name}({args})")
            result = tool_map[name](**args)
            messages.append({"role": "tool", "content": result})


if __name__ == "__main__":
    run_agent(
        "Give me a complete morning brief: overall wealth across equity and mutual funds, "
        "today's equity movement, MF portfolio status, and active SIPs."
    )
