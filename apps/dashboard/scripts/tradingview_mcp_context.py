"""Read-only TradingView MCP cross-check for the dashboard instruments."""

import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


REQUESTS = {
    "ZEC": ("multi_timeframe_analysis", {"symbol": "ZECUSDT", "exchange": "BINANCE"}),
    "GOLD": ("futures_category_snapshot", {"category": "metals"}),
}


async def main():
    instrument = sys.argv[1].upper() if len(sys.argv) > 1 else ""
    if instrument not in REQUESTS:
        raise SystemExit("Unsupported instrument")

    tool, arguments = REQUESTS[instrument]
    server = StdioServerParameters(
        command=os.environ.get("TRADINGVIEW_MCP_UVX", "uvx"),
        args=["--from", "tradingview-mcp-server", "tradingview-mcp"],
    )
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool, arguments)

    response = {
        "instrument": instrument,
        "tool": tool,
        "isError": bool(result.isError),
        "structuredContent": getattr(result, "structuredContent", None),
        "content": [
            {"type": item.type, "text": item.text}
            for item in (result.content or [])
            if getattr(item, "type", None) == "text"
        ],
    }
    print(json.dumps(response, ensure_ascii=False, default=str))


asyncio.run(main())
