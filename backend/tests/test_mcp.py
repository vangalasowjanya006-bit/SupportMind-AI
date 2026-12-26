import asyncio

from fastmcp import Client

from app.mcp import server as mcp_server


def test_mcp_customer_lookup(db_session):
    async def run():
        async with Client(mcp_server.mcp) as c:
            return await c.call_tool("customer_lookup", {"customer_id": "C1001"})

    result = asyncio.run(run())
    assert result.data["found"] is True
    assert result.data["name"] == "Alice Smith"


def test_mcp_customer_lookup_not_found(db_session):
    async def run():
        async with Client(mcp_server.mcp) as c:
            return await c.call_tool("customer_lookup", {"customer_id": "NOPE"})

    result = asyncio.run(run())
    assert result.data["found"] is False


def test_mcp_transaction_lookup(db_session):
    async def run():
        async with Client(mcp_server.mcp) as c:
            return await c.call_tool("transaction_lookup", {"customer_id": "C1001"})

    result = asyncio.run(run())
    assert len(result.data) == 2


def test_mcp_policy_search(db_session):
    async def run():
        async with Client(mcp_server.mcp) as c:
            return await c.call_tool("policy_search", {"query": "duplicate charge refund approval"})

    result = asyncio.run(run())
    assert len(result.data) >= 1
    assert result.data[0]["title"] == "Refund Policy"


def test_mcp_support_case_lookup_not_found(db_session):
    async def run():
        async with Client(mcp_server.mcp) as c:
            return await c.call_tool("support_case_lookup", {"case_id": "CASE-MISSING"})

    result = asyncio.run(run())
    assert result.data["found"] is False
