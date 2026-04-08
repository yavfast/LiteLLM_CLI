from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from llmc import __version__
from llmc.app import LLMCApplication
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
    run_parser.add_argument("--provider", choices=["mock", "auto"], default="auto")
    run_parser.add_argument("--role", default="main_agent")
    run_parser.add_argument("--model", default="")
    run_parser.add_argument("--thinking", default="")
    run_parser.add_argument("--json", action="store_true")

    config_parser = subparsers.add_parser("config", help="Show configuration")
    config_parser.add_argument("section", nargs="?", default="")

    subparsers.add_parser("models", help="List available models")

    return parser


def main(argv: list[str] | None = None) -> int:
    _load_dotenv(Path.home() / ".env")
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.config_dir:
        os.environ["LLMC_CONFIG_DIR"] = args.config_dir
    root_dir = Path.cwd()
    provider_override = None if getattr(args, "provider", "auto") == "auto" else args.provider
    app = LLMCApplication(root_dir=root_dir, provider_override=provider_override)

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

    if args.command == "models":
        app.run_once("/models")
        return 0

    return app.repl()