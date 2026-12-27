
import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    server = StdioServerParameters(
        command=sys.executable,
        args=[
            str(Path(__file__).resolve().parents[1]
                / "backend" / "mcp_server.py")
        ]
    )

    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:

            await session.initialize()

            tools = await session.list_tools()

            print("\n===== MCP TOOLS =====")

            for tool in tools.tools:
                print(tool.name)

            print("\n===== HEALTH TEST =====")

            result = await session.call_tool(
                "check_health", {}
            )

            print(result.content)

            if result.isError:
                raise RuntimeError("MCP health test failed")

            print("\n===== RECOMMENDATION TEST =====")

            result = await session.call_tool(
                "recommend_food",
                {
                    "text": "spicy vegetarian food under 300",
                    "city": "Bengaluru",
                    "diet": "veg",
                    "allergens": ["peanut"],
                    "budget": 300
                }
            )

            print(result.content)

            if result.isError:
                raise RuntimeError("MCP recommendation call failed")

            print("\n===== MCP TOOL CALLS COMPLETED =====")


if __name__ == "__main__":
    asyncio.run(main())
