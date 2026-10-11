"""Managed artifact store and fixed-command adapters; hardware upload is CLI-only."""

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

from .generate import json_text, render_project
from .models import DesignError, DesignRequest


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def object_digest(value) -> str:
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


class ProjectStore:
    def __init__(self, root: str | Path | None = None):
        self.root = Path(root or os.environ.get("GPIO_MCP_PROJECT_ROOT", "generated")).resolve()

    def path(self, project_id: str) -> Path:
        if not re.fullmatch(r"[a-f0-9]{32}", project_id):
            raise DesignError("invalid_project_id", "Use the managed project ID returned by generation")
        path = (self.root / project_id).resolve()
        if path.parent != self.root or not path.is_dir():
            raise DesignError("unknown_project", "Project is absent or outside the managed root")
        return path

    def create(self, request: DesignRequest) -> dict:
        files = render_project(request)  # validate before touching disk
        project_id = uuid.uuid4().hex
        path = self.root / project_id
        path.mkdir(parents=True, exist_ok=False)
        for name, content in files.items():
            target = path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8", newline="\n")
        return {
            "ok": True,
            "project_id": project_id,
            "path": str(path),
            "files": sorted(files),
            "plan": json.loads(files["plan.json"]),
        }

    def verify(self, project_id):
        path = self.path(project_id)
        try:
            request = DesignRequest.model_validate_json((path / "request.json").read_text(encoding="utf-8"))
            expected = render_project(request)
        except (ValueError, OSError) as exc:
            raise DesignError("invalid_project", "Project request cannot be validated") from exc
        for name, content in expected.items():
            target = path / name
            if target.is_symlink() or not target.is_file() or not target.resolve().is_relative_to(path):
                raise DesignError(
                    "artifact_modified", "Missing or redirected generated artifact", {"file": name}
                )
            if target.read_bytes() != content.encode("utf-8"):
                raise DesignError(
                    "artifact_modified",
                    "Generated files changed; generate a new reviewed project",
                    {"file": name},
                )
        # Block extra code/config/build hooks in a managed project. Toolchains are trusted dependencies.
        allowed_metadata = {
            "build-result.json",
            "compile.log",
            "flash-review.json",
            "upload.log",
        }
        for entry in path.rglob("*"):
            relative = entry.relative_to(path).as_posix()
            if relative.startswith(".pio/"):
                continue
            if entry.is_symlink() or not entry.resolve().is_relative_to(path):
                raise DesignError("artifact_modified", "Redirected project path", {"file": relative})
            if relative.startswith(".simulation/"):
                from .simulation import SIMULATION_FILES

                parts = entry.relative_to(path).parts
                if (len(parts) == 2 and entry.is_dir() and re.fullmatch(r"[a-f0-9]{32}", parts[1])) or (
                    len(parts) == 3
                    and re.fullmatch(r"[a-f0-9]{32}", parts[1])
                    and entry.is_file()
                    and parts[2] in SIMULATION_FILES
                ):
                    continue
                raise DesignError("artifact_modified", "Unexpected simulation artifact", {"file": relative})
            if entry.is_file() and relative not in expected and relative not in allowed_metadata:
                raise DesignError(
                    "artifact_modified", "Unexpected file in managed project", {"file": relative}
                )
        return path, request, {name: digest(text.encode()) for name, text in expected.items()}

    def simulate(self, project_id, scenario=None):
        from .simulation import simulate

        return simulate(self, project_id, scenario)

    def compile(self, project_id: str, timeout_seconds: int = 600) -> dict:
        path, _, hashes = self.verify(project_id)
        if importlib.util.find_spec("platformio") is None:
            return {"ok": False, "status": "unavailable", "message": "Install the project [build] extra."}
        # Invalidate old successful build evidence before every attempt.
        (path / "build-result.json").write_text(
            json_text({"ok": False, "status": "in_progress"}), encoding="utf-8"
        )
        result = run_command(
            [sys.executable, "-m", "platformio", "run", "-e", "target"], path, timeout_seconds, "compile.log"
        )
        if result["ok"]:
            binaries = self.binary_hashes(path)
            _, _, current_hashes = self.verify(project_id)
            if hashes != current_hashes:
                raise DesignError("artifact_modified", "Source changed while compilation was running")
            if not binaries:
                result = {
                    "ok": False,
                    "status": "missing_binary",
                    "message": "Compiler produced no firmware.",
                }
            else:
                result.update({"source_hashes": hashes, "binary_hashes": binaries})
        (path / "build-result.json").write_text(json_text(result), encoding="utf-8", newline="\n")
        return result

    @staticmethod
    def binary_hashes(path):
        build = path / ".pio" / "build" / "target"
        if not build.is_dir():
            return {}
        result = {}
        for file in sorted(build.rglob("*")):
            if file.suffix in {".bin", ".hex", ".elf"}:
                if file.is_symlink() or not file.resolve().is_relative_to(path):
                    raise DesignError("artifact_modified", "Redirected build artifact")
                result[file.relative_to(path).as_posix()] = digest(file.read_bytes())
        return result

    def verified_build(self, project_id):
        path, request, sources = self.verify(project_id)
        try:
            result = json.loads((path / "build-result.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise DesignError(
                "compile_required", "Compile through this project's CLI or MCP tool first"
            ) from exc
        if not result.get("ok") or result.get("source_hashes") != sources:
            raise DesignError("compile_required", "Successful build for these exact sources is required")
        binaries = self.binary_hashes(path)
        from .catalog import board_profile

        suffix = board_profile(request.board)["firmware_suffix"]
        firmware = f".pio/build/target/firmware.{suffix}"
        if firmware not in binaries or result.get("binary_hashes") != binaries:
            raise DesignError("artifact_modified", "Compiled firmware is missing or changed; compile again")
        return path, request, sources, binaries

    def prepare_flash(self, project_id: str, port: str):
        if not re.fullmatch(r"COM[1-9][0-9]{0,3}|/dev/(?:tty|cu\.)[A-Za-z0-9._-]+", port):
            raise DesignError("invalid_port", "Use an explicit COM port or /dev/tty... or /dev/cu.... device")
        path, request, sources, binaries = self.verified_build(project_id)
        review = {
            "project_id": project_id,
            "board": request.board,
            "port": port,
            "source_hashes": sources,
            "binary_hashes": binaries,
            "action": "PlatformIO nobuild upload through USB UART",
        }
        review["review_digest"] = object_digest(review)
        (path / "flash-review.json").write_text(json_text(review), encoding="utf-8", newline="\n")
        return {
            "ok": True,
            "status": "approval_required",
            "review": review,
            "message": "Review wiring and exact board, then run the local interactive approve-flash CLI. "
            "The MCP server cannot approve or perform an upload.",
            "command_arguments": ["gpio-plan", "--root", str(self.root), "approve-flash", project_id, port],
        }


def run_command(arguments, cwd, timeout, log_name):
    try:
        result = subprocess.run(
            arguments,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
        )
        output = result.stdout + result.stderr
        (cwd / log_name).write_text(output, encoding="utf-8")
        return {
            "ok": result.returncode == 0,
            "status": "passed" if result.returncode == 0 else "failed",
            "exit_code": result.returncode,
            "log": str(cwd / log_name),
            "output_tail": output[-6000:],
        }
    except subprocess.TimeoutExpired:
        (cwd / log_name).write_text("Command timed out; result unverified.\n", encoding="utf-8")
        return {"ok": False, "status": "timeout", "log": str(cwd / log_name)}
    except OSError as exc:
        return {"ok": False, "status": "unavailable", "message": str(exc)}


def interactive_flash(store: ProjectStore, project_id: str, port: str):
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise DesignError(
            "human_approval_required", "Upload requires a human in an interactive local terminal"
        )
    prepared = store.prepare_flash(project_id, port)
    print(json_text(prepared["review"]))
    print("Verify board/module revision, port, power, wiring and the compiled firmware listed above.")
    phrase = f"FLASH {project_id} {port} {prepared['review']['review_digest'][:12]}"
    answer = input(f"Type exactly '{phrase}' to approve hardware flashing (anything else cancels): ")
    if answer != phrase:
        return {"ok": False, "status": "cancelled"}
    current = store.prepare_flash(project_id, port)
    if current["review"]["review_digest"] != prepared["review"]["review_digest"]:
        raise DesignError("approval_stale", "Project or firmware changed after review; approval rejected")
    # No rebuild after approval. Toolchain/framework files are part of the trusted local installation.
    return run_command(
        [
            sys.executable,
            "-m",
            "platformio",
            "run",
            "-e",
            "target",
            "-t",
            "nobuild",
            "-t",
            "upload",
            "--upload-port",
            port,
        ],
        store.path(project_id),
        180,
        "upload.log",
    )
