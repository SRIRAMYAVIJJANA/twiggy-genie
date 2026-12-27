
import asyncio
import httpx

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main():
    token = input("Paste your access token: ").strip()

    server_url = "http://127.0.0.1:8001/mcp"

    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {token}"},
        timeout=30.0
    ) as http_client:

        async with streamable_http_client(
            server_url,
            http_client=http_client
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream,
                write_stream
            ) as session:

                await session.initialize()

                print("\nConnected to Twiggy Genie MCP!")

                print("\n--- CANCEL ORDER #2 ---")

                result = await session.call_tool(
                    "cancel_order",
                    {"order_id": 2}
                )

                print(result)

                print("\n--- Cancellation TEST COMPLETED ---")


if __name__ == "__main__":
    asyncio.run(main())
