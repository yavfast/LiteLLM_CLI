from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from llmc import __version__
from llmc.app import LLMCApplication
from llmc.commands import CLI_COMMAND_METADATA
from llmc.providers import normalize_model_name


def _load_dotenv(path: Path) -> None:
    """Load KEY=VALUE pairs from a file into os.environ (no overwrite)."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        key = key.strip()
        value = value.strip().strip("\"'")
        if key:
            os.environ.setdefault(key, value)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="llmc", description="Minimalist context-aware LLM client")
    parser.add_argument("--version", action="version", version=f"llmc {__version__}")
    parser.add_argument("--config-dir", default="", help="Override config directory (default: ~/.config/llmc)")

    subparsers = parser.add_subparsers(dest="command")

    run_parser = subparsers.add_parser("run", help="Run a single prompt")
    run_parser.add_argument("prompt", nargs="?", default="")
    run_parser.add_argument("--role", default="main_agent")
    run_parser.add_argument("--model", default="")
    run_parser.add_argument("--thinking", default="")
    run_parser.add_argument("--json", action="store_true")

    config_parser = subparsers.add_parser("config", help="Show configuration")
    config_parser.add_argument("section", nargs="?", default="")

    # [C_LLMC_02_08] / [SP_LLMC_09_01] — CLI-scope registry commands are
    # declared once in llmc.commands.CLI_COMMAND_METADATA; we construct
    # matching subparsers here and dispatch them via the registry in main().
    for name, help_text in CLI_COMMAND_METADATA:
        subparsers.add_parser(name, help=help_text)

    return parser


def main(argv: list[str] | None = None) -> int:
    _load_dotenv(Path.home() / ".env")
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.config_dir:
        os.environ["LLMC_CONFIG_DIR"] = args.config_dir
    root_dir = Path.cwd()
    app = LLMCApplication(root_dir=root_dir)

    if args.command == "run":
        prompt = args.prompt
        if not prompt:
            try:
                prompt = input().strip()
            except EOFError:
                prompt = ""
        if args.role:
            app.current_role = args.role
        if args.model:
            app.current_model = normalize_model_name(args.model)
        if args.thinking:
            app.current_thinking_override = args.thinking.strip().lower()
        result = app.run_once(prompt, json_mode=args.json)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    if args.command == "config":
        snapshot = app.config_snapshot()
        if args.section:
            snapshot = snapshot.get(args.section, {})
        print(json.dumps(snapshot, ensure_ascii=False, indent=2))
        return 0

    # [SP_LLMC_09_01] — dispatch every registry-backed CLI command through
    # the same CommandDef handler used by REPL/TUI. No per-command branch.
    registry_command = app.command_registry.get(args.command) if args.command else None
    if registry_command is not None and "cli" in registry_command.scopes:
        outcome = registry_command.handler([])
        if outcome.message:
            print(outcome.message)
        return 0

    return app.repl()