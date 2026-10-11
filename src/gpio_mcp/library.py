"""Searchable versioned hardware library, with explicit integration support."""

from copy import deepcopy
from typing import Literal

from .catalog import BOARDS, COMPONENTS, REFERENCE_BOARDS, REFERENCE_COMPONENTS
from .models import DesignError

LIBRARY_VERSION = "1.0.0"


def board_entry(board_id):
    entries = BOARDS | REFERENCE_BOARDS
    if board_id not in entries:
        raise DesignError("unknown_board", "Board is absent from the library", {"board": board_id})
    return deepcopy(entries[board_id])


def component_entry(component_id):
    entries = COMPONENTS | REFERENCE_COMPONENTS
    if component_id not in entries:
        raise DesignError("unknown_component", "Component is absent from the library", {"kind": component_id})
    return deepcopy(entries[component_id])


def search_library(
    query: str = "",
    entry_type: Literal["all", "board", "component"] = "all",
    category: str = "",
    interface: str = "",
    supported_only: bool = False,
    limit: int = 50,
    offset: int = 0,
):
    if entry_type not in {"all", "board", "component"} or not 1 <= limit <= 100 or not 0 <= offset <= 10000:
        raise DesignError(
            "invalid_filter", "Use entry_type all/board/component, limit 1..100 and offset 0..10000"
        )
    entries = []
    for kind, registry in (
        ("board", BOARDS | REFERENCE_BOARDS),
        ("component", COMPONENTS | REFERENCE_COMPONENTS),
    ):
        if entry_type not in {"all", kind}:
            continue
        for key, profile in registry.items():
            tokens = query.lower().split()
            haystack = " ".join(
                [
                    key,
                    profile["name"],
                    profile.get("category", ""),
                    profile.get("family", ""),
                    *profile.get("interface", []),
                ]
            ).lower()
            if any(token not in haystack for token in tokens):
                continue
            if category and category.lower() != profile.get("category", "").lower():
                continue
            if interface and interface.lower() not in [v.lower() for v in profile.get("interface", [])]:
                continue
            if supported_only and not profile["supported"]:
                continue
            entries.append(
                {
                    "id": key,
                    "entry_type": kind,
                    "name": profile["name"],
                    "category": profile.get("category"),
                    "interface": profile.get("interface"),
                    "supported": profile["supported"],
                    "support": profile["support"],
                    "sources": profile["sources"],
                    "missing": profile.get("missing", []),
                }
            )
    entries.sort(key=lambda entry: (not entry["supported"], entry["entry_type"], entry["id"]))
    return {
        "library_version": LIBRARY_VERSION,
        "total": len(entries),
        "offset": offset,
        "results": deepcopy(entries[offset : offset + limit]),
        "next_offset": offset + limit if offset + limit < len(entries) else None,
        "counts": {
            "boards": len(BOARDS) + len(REFERENCE_BOARDS),
            "supported_boards": len(BOARDS),
            "components": len(COMPONENTS) + len(REFERENCE_COMPONENTS),
            "supported_components": len(COMPONENTS),
        },
    }
