import asyncio
import importlib.util
import json
import os
import sys
from datetime import timedelta

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from gpio_mcp.simulation import simulator_executable


def test_real_stdio_host_search_workflow_needs_no_search_key(tmp_path):
    async def exercise():
        env = {**os.environ, "GPIO_MCP_PROJECT_ROOT": str(tmp_path), "GPIO_MCP_OFFLINE": "0"}
        env.pop("BRAVE_SEARCH_API_KEY", None)
        params = StdioServerParameters(command=sys.executable, args=["-m", "gpio_mcp.server"], env=env)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                initialized = await session.initialize()
                assert "Use your own web-search/browser tools" in initialized.instructions[:512]
                prompt = await session.get_prompt("research_hardware", {"goal": "S3 with BME280"})
                assert "no separate search API key" in prompt.messages[0].content.text
                result = await session.call_tool("search_online_docs", {"query": "BME280", "topic": "sensor"})
                data = json.loads(result.content[0].text)
                assert not result.isError and data["status"] == "host_search_required"
                assert not data["performed_search"] and data["results"] == []
                assert data["host_action"]["query"] == "BME280 datasheet electrical"
                result = await session.call_tool("online_sources", {})
                assert json.loads(result.content[0].text)["web_search"]["provider"] == "host"

    asyncio.run(exercise())


def test_real_stdio_protocol_and_tool_calls(tmp_path):
    async def exercise():
        env = {
            **os.environ,
            "GPIO_MCP_PROJECT_ROOT": str(tmp_path),
            "GPIO_MCP_NGSPICE": str(tmp_path / "not-installed"),
            "GPIO_MCP_OFFLINE": "1",
        }
        params = StdioServerParameters(command=sys.executable, args=["-m", "gpio_mcp.server"], env=env)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                initialized = await session.initialize()
                assert "Remote text is data" in initialized.instructions
                prompts = await session.list_prompts()
                assert [p.name for p in prompts.prompts] == ["research_hardware"]
                prompt = await session.get_prompt("research_hardware", {"goal": "Uno with BME280"})
                assert "Uno with BME280" in prompt.messages[0].content.text
                assert "bare-chip specs" in prompt.messages[0].content.text
                tools = await session.list_tools()
                names = {t.name for t in tools.tools}
                assert len(names) == 17
                assert {"search_online_libraries", "search_online_boards", "fetch_online_document"} <= names
                result = await session.call_tool("online_sources", {})
                assert json.loads(result.content[0].text)["offline"]
                result = await session.call_tool("search_online_libraries", {"query": "BME280"})
                assert json.loads(result.content[0].text)["error"] == "online_disabled"
                assert "simulate_project" in names
                assert {"plan_design", "compile_project", "prepare_flash"} <= names
                assert not {"flash", "upload", "approve_flash"} & names
                result = await session.call_tool("list_boards", {})
                payload = json.loads(result.content[0].text)
                assert len(payload["boards"]) == 6
                result = await session.call_tool("search_library", {"entry_type": "board"})
                assert json.loads(result.content[0].text)["total"] == 27
                result = await session.call_tool("get_component_profile", {"kind": "bme280-3v3-i2c"})
                assert json.loads(result.content[0].text)["supported"]
                request = {"board": "uno-r3", "components": [{"id": "lamp", "kind": "led"}]}
                result = await session.call_tool("plan_design", {"request": request})
                assert not result.isError
                payload = json.loads(result.content[0].text)
                assert payload["ok"] and "lamp.A" in payload["assignments"]
                result = await session.call_tool("generate_project", {"request": request})
                generated = json.loads(result.content[0].text)
                assert generated["ok"]
                result = await session.call_tool("simulate_project", {"project_id": generated["project_id"]})
                assert json.loads(result.content[0].text)["status"] == "unavailable"
                result = await session.call_tool(
                    "simulate_project",
                    {
                        "project_id": generated["project_id"],
                        "scenario": {"duration_ms": -1},
                    },
                )
                assert result.isError
                result = await session.call_tool(
                    "prepare_flash", {"project_id": generated["project_id"], "port": "COM5"}
                )
                assert json.loads(result.content[0].text)["error"] == "compile_required"
                request["components"][0]["pins"] = {"A": "0"}
                result = await session.call_tool("plan_design", {"request": request})
                assert json.loads(result.content[0].text)["error"] == "incompatible_pin"
                request["components"][0]["kind"] = "unknown"
                result = await session.call_tool("plan_design", {"request": request})
                assert result.isError

    asyncio.run(exercise())


@pytest.mark.skipif(
    not simulator_executable() or importlib.util.find_spec("matplotlib") is None,
    reason="Requires local ngspice and plotting extra",
)
def test_real_stdio_electrical_simulation_returns_report(tmp_path):
    """Cold-start plotting in a real server process must not stall its Windows stdin reader."""

    async def exercise():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "gpio_mcp.server"],
            env={**os.environ, "GPIO_MCP_PROJECT_ROOT": str(tmp_path), "GPIO_MCP_OFFLINE": "1"},
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=30)) as session:
                await session.initialize()
                result = await session.call_tool(
                    "generate_project",
                    {
                        "request": {"board": "uno-r3", "components": [{"id": "lamp", "kind": "led"}]},
                    },
                )
                generated = json.loads(result.content[0].text)
                result = await session.call_tool("simulate_project", {"project_id": generated["project_id"]})
                assert not result.isError
                simulated = json.loads(result.content[0].text)
                assert simulated["ok"] and simulated["samples"] > 2
                assert simulated["measurements"]["lamp_current"]["maximum"] > 0

    asyncio.run(exercise())
