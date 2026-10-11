"""Real example builds for CI and local verification. Never performs an upload."""

import argparse
import json
import sys
from pathlib import Path

from gpio_mcp.models import DesignRequest
from gpio_mcp.projects import ProjectStore


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--example",
        choices=["uno", "esp32s3", "nano", "mega", "esp32s3-n8", "esp32", "sensor-library"],
        action="append",
    )
    parser.add_argument("--root", type=Path, default=Path("generated"))
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[1]
    results = {}
    store = ProjectStore(args.root)
    for name in args.example or ["uno", "esp32s3", "nano", "mega", "esp32s3-n8", "esp32", "sensor-library"]:
        request = DesignRequest.model_validate_json((project / "examples" / f"{name}.json").read_text())
        generated = store.create(request)
        print(f"Building {name}: {generated['project_id']}", flush=True)
        result = store.compile(generated["project_id"], timeout_seconds=900)
        results[name] = {"project_id": generated["project_id"], "build": result}
        print(json.dumps(result, indent=2), flush=True)
    print(json.dumps(results, indent=2))
    return 0 if all(r["build"]["ok"] for r in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
