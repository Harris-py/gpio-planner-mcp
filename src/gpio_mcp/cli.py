import argparse
import json
import sys
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from . import online
from .catalog import BOARDS, COMPONENTS, REFERENCE_BOARDS, REFERENCE_COMPONENTS
from .generate import json_text
from .library import board_entry, component_entry, search_library
from .models import DesignError, DesignRequest
from .projects import ProjectStore, interactive_flash
from .simulation import SimulationScenario
from .solver import solve, validate_assignment


def main():
    parser = argparse.ArgumentParser(description="Explainable GPIO planning and reviewed firmware projects")
    parser.add_argument("--root", default=None, help="Managed project root (or GPIO_MCP_PROJECT_ROOT)")
    commands = parser.add_subparsers(dest="command", required=True)
    boards = commands.add_parser("boards")
    boards.add_argument("--all", action="store_true", help="Include reference entries")
    components = commands.add_parser("components")
    components.add_argument("--all", action="store_true", help="Include reference entries")
    component = commands.add_parser("component")
    component.add_argument("kind")
    library = commands.add_parser("library")
    library.add_argument("query", nargs="?", default="")
    library.add_argument("--type", choices=["all", "board", "component"], default="all")
    library.add_argument("--category", default="")
    library.add_argument("--interface", default="")
    library.add_argument("--supported-only", action="store_true")
    library.add_argument("--limit", type=int, default=50)
    library.add_argument("--offset", type=int, default=0)
    profile = commands.add_parser("profile")
    profile.add_argument("board")
    commands.add_parser("online-sources")
    online_lib = commands.add_parser("online-libraries")
    online_lib.add_argument("query")
    online_lib.add_argument("--source", choices=["arduino", "platformio", "github"], default="platformio")
    online_lib.add_argument("--page", type=int, default=1)
    online_board = commands.add_parser("online-boards")
    online_board.add_argument("query")
    online_board.add_argument("--platform", choices=["all", "atmelavr", "espressif32"], default="all")
    board_manifest = commands.add_parser("online-board")
    board_manifest.add_argument("board_id")
    board_manifest.add_argument("--platform", choices=["atmelavr", "espressif32"], default="espressif32")
    online_docs = commands.add_parser("online-docs")
    online_docs.add_argument("query")
    online_docs.add_argument("--topic", choices=["sensor", "board", "firmware"], default="sensor")
    document = commands.add_parser("online-document")
    document.add_argument("url")
    document.add_argument("--max-chars", type=int, default=12000)
    for sub in (online_lib, online_board, online_docs):
        sub.add_argument("--limit", type=int, default=10)
    for sub in (online_lib, online_board, board_manifest, online_docs, document):
        sub.add_argument("--refresh", action="store_true")
    for name in ("plan", "generate", "validate"):
        sub = commands.add_parser(name)
        sub.add_argument("request", type=Path)
        if name == "validate":
            sub.add_argument("assignments", type=Path, help="JSON object of signal-to-pin assignments")
    for name in ("compile", "prepare-flash", "approve-flash"):
        sub = commands.add_parser(name)
        sub.add_argument("project_id")
        if "flash" in name:
            sub.add_argument("port")
    simulation = commands.add_parser("simulate")
    simulation.add_argument("project_id")
    simulation.add_argument("--scenario", type=Path, help="Electrical stimulus JSON; optional defaults")
    args = parser.parse_args()
    store = ProjectStore(args.root)
    try:
        if args.command == "online-sources":
            result = online.online_sources()
        elif args.command == "online-libraries":
            result = online.search_online_libraries(
                args.query, args.source, args.limit, args.page, args.refresh
            )
        elif args.command == "online-boards":
            result = online.search_online_boards(args.query, args.platform, args.limit, args.refresh)
        elif args.command == "online-board":
            result = online.get_online_board(args.board_id, args.platform, args.refresh)
        elif args.command == "online-docs":
            result = online.search_online_docs(args.query, args.topic, args.limit, args.refresh)
        elif args.command == "online-document":
            result = online.fetch_online_document(args.url, args.max_chars, args.refresh)
        elif args.command == "boards":
            registry = BOARDS | REFERENCE_BOARDS if args.all else BOARDS
            result = {k: {"name": v["name"], "supported": v["supported"]} for k, v in registry.items()}
        elif args.command == "components":
            result = COMPONENTS | REFERENCE_COMPONENTS if args.all else COMPONENTS
        elif args.command == "component":
            result = component_entry(args.kind)
        elif args.command == "library":
            result = search_library(
                args.query,
                args.type,
                args.category,
                args.interface,
                args.supported_only,
                args.limit,
                args.offset,
            )
        elif args.command == "profile":
            result = board_entry(args.board)
        elif args.command in ("plan", "generate", "validate"):
            request = DesignRequest.model_validate_json(args.request.read_text(encoding="utf-8"))
            if args.command == "plan":
                result = solve(request)
            elif args.command == "generate":
                result = store.create(request)
            else:
                assignments = TypeAdapter(dict[str, str]).validate_python(
                    json.loads(args.assignments.read_text(encoding="utf-8"))
                )
                result = validate_assignment(request, assignments)
        elif args.command == "compile":
            result = store.compile(args.project_id)
        elif args.command == "simulate":
            scenario = (
                SimulationScenario.model_validate_json(args.scenario.read_text(encoding="utf-8"))
                if args.scenario
                else SimulationScenario()
            )
            result = store.simulate(args.project_id, scenario)
        elif args.command == "prepare-flash":
            result = store.prepare_flash(args.project_id, args.port)
        else:
            result = interactive_flash(store, args.project_id, args.port)
    except DesignError as exc:
        result = exc.as_dict()
    except (ValidationError, ValueError, OSError) as exc:
        result = {"ok": False, "error": "invalid_input", "message": str(exc)}
    print(json_text(result))
    if result.get("ok") is False:
        sys.exit(1)


if __name__ == "__main__":
    main()
