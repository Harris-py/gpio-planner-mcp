"""Exercise the real stdio server without an LLM, hardware uploads or host-setting changes."""

import argparse
import asyncio
import json
import os
import shutil
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def exercise(args):
    project = Path(__file__).resolve().parents[1]
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    report = {
        "tested_at": datetime.now(UTC).isoformat(),
        "transport": "MCP stdio",
        "checks": [],
        "projects": {},
        "hardware_flashing": "not performed",
    }
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "gpio_mcp.server"],
        cwd=str(project),
        env={**os.environ, "GPIO_MCP_PROJECT_ROOT": str(args.root.resolve())},
    )

    def check(name, condition, details=None):
        report["checks"].append({"name": name, "passed": bool(condition), "details": details})
        print(name, "PASS" if condition else "FAIL", flush=True)
        (output / "results.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        if not condition:
            raise RuntimeError(f"Host check failed: {name}")

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=timedelta(minutes=15)) as session:
            initialized = await session.initialize()
            report["server"] = initialized.serverInfo.model_dump()
            report["protocol_version"] = initialized.protocolVersion
            names = {tool.name for tool in (await session.list_tools()).tools}
            report["tools"] = sorted(names)
            check(
                "Discovery: 17 tools and no hardware upload tool",
                len(names) == 17 and not {"flash", "upload", "approve_flash"} & names,
            )
            prompt = await session.get_prompt("research_hardware", {"goal": "Uno and ESP32 sensors"})
            check("Research prompt", "bare-chip specs" in prompt.messages[0].content.text)

            async def call(name, arguments=None):
                result = await session.call_tool(name, arguments or {})
                if result.isError:
                    raise RuntimeError(f"MCP tool {name} failed: {result.content[0].text}")
                return json.loads(result.content[0].text)

            boards = await call("list_boards")
            check("Integrated board lookup", len(boards["boards"]) == 6)
            library = await call("search_library", {"entry_type": "all", "limit": 100})
            check("Offline board/sensor catalog", library["total"] == 91, library["counts"])
            board = await call("get_board_profile", {"board": "uno-r3"})
            check("Exact board profile", board["supported"] and board["id"] == "uno-r3")
            components = await call("lookup_components", {"query": "bme280"})
            check("Sensor search", "bme280-3v3-i2c" in components["components"])
            component = await call("get_component_profile", {"kind": "bme280-3v3-i2c"})
            check("Integrated sensor profile", component["supported"])
            sources = await call("online_sources")
            check("Online provider settings", "arduino" in sources["firmware_registries"])

            if args.online:
                for source in ("arduino", "platformio", "github"):
                    result = await call(
                        "search_online_libraries",
                        {
                            "query": "BME280",
                            "source": source,
                            "limit": 2,
                            "refresh": True,
                        },
                    )
                    check(
                        f"Live {source} library search",
                        result.get("ok") and result["results"] and result["provenance"]["status"] == "live",
                        {
                            "total": result.get("total"),
                            "provenance": result.get("provenance"),
                            "candidates": result.get("results"),
                        },
                    )
                result = await call(
                    "search_online_boards",
                    {
                        "query": "esp32-s3",
                        "platform": "espressif32",
                        "refresh": True,
                    },
                )
                check("Live ESP32 board search", result["ok"] and result["results"], result)
                result = await call(
                    "get_online_board",
                    {
                        "board_id": "uno",
                        "platform": "atmelavr",
                        "refresh": True,
                    },
                )
                check("Live AVR build manifest", result["ok"] and not result["supported"], result)
                result = await call(
                    "fetch_online_document",
                    {
                        "url": "https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html",
                        "refresh": True,
                    },
                )
                check(
                    "Primary documentation fetch",
                    result["ok"] and bool(result["text"]),
                    {key: result[key] for key in ("provenance", "sha256", "format", "truncated")},
                )
                result = await call("search_online_docs", {"query": "BME280"})
                check(
                    "Host web-search handoff is explicit; no provider key required",
                    result.get("status") == "host_search_required"
                    and result["host_action"]["capability"] == "web_search"
                    and not result["requires_api_key"]
                    and not result["performed_search"]
                    and not result["results"],
                    {"status": result.get("status"), "query": result["host_action"]["query"]},
                )

            for name in ("uno", "sensor-library"):
                request = json.loads((project / "examples" / f"{name}.json").read_text(encoding="utf-8"))
                plan = await call("plan_design", {"request": request})
                check(f"{name}: pin allocation", plan["ok"], plan["assignments"])
                validation = await call(
                    "validate_design", {"request": request, "assignments": plan["assignments"]}
                )
                check(f"{name}: independent validation", validation["ok"])
                generated = await call("generate_project", {"request": request})
                check(f"{name}: wiring and firmware generation", generated["ok"])
                project_id = generated["project_id"]
                local = Path(generated["path"])
                report["projects"][name] = {"project_id": project_id, "path": str(local), "plan": plan}
                target = output / name
                target.mkdir(exist_ok=True)
                for file in (
                    "wiring.svg",
                    "WIRING.md",
                    "netlist.json",
                    "plan.json",
                    "request.json",
                    "platformio.ini",
                ):
                    shutil.copy2(local / file, target / file)
                shutil.copy2(local / "src/main.cpp", target / "main.cpp")
                simulation = await call("simulate_project", {"project_id": project_id})
                check(
                    f"{name}: local electrical simulation",
                    simulation["ok"],
                    {key: simulation.get(key) for key in ("backend", "samples", "measurements")},
                )
                runs = sorted((local / ".simulation").iterdir(), key=lambda p: p.stat().st_mtime)
                for file in (
                    "report.html",
                    "waveforms.png",
                    "waveforms.svg",
                    "traces.csv",
                    "scenario.json",
                    "circuit.cir",
                ):
                    shutil.copy2(runs[-1] / file, target / file)
                if args.compile:
                    build = await call("compile_project", {"project_id": project_id})
                    check(
                        f"{name}: real firmware build",
                        build["ok"],
                        {key: build.get(key) for key in ("status", "source_hashes", "binary_hashes")},
                    )
                    review = await call("prepare_flash", {"project_id": project_id, "port": "COM5"})
                    check(f"{name}: approval required before upload", review["status"] == "approval_required")

            unsafe = {"board": "uno-r3", "components": [{"id": "climate", "kind": "bme280-3v3-i2c"}]}
            rejected = await call("plan_design", {"request": unsafe})
            check("Reject incompatible 5V board/3.3V-only sensor", rejected.get("ok") is False, rejected)
            conflict = {
                "board": "uno-r3",
                "components": [
                    {"id": "one", "kind": "led", "pins": {"A": "2"}},
                    {"id": "two", "kind": "led", "pins": {"A": "2"}},
                ],
            }
            rejected = await call("plan_design", {"request": conflict})
            check("Reject conflicting GPIO assignments", rejected.get("ok") is False, rejected)
    report["passed"] = all(item["passed"] for item in report["checks"])
    (output / "results.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("Live MCP host checks passed:", len(report["checks"]), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Managed test-project directory")
    parser.add_argument("--output", type=Path, required=True, help="Report and review-artifact directory")
    parser.add_argument("--online", action="store_true", help="Exercise live internet providers")
    parser.add_argument("--compile", action="store_true", help="Compile Uno and nine-sensor ESP32 firmware")
    asyncio.run(exercise(parser.parse_args()))


if __name__ == "__main__":
    main()
