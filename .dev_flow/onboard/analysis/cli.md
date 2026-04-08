# Module Analysis: cli

Layer: 6
File: src/llmc/cli.py
Status: analyzed

## Purpose

CLI entrypoint via `argparse`. Maps command-line arguments to `LLMCApplication` calls.
Exports `main()` as the `llmc` console script.

## Commands

| Command | Arguments | Behavior |
|---------|-----------|----------|
| `run` | `prompt`, `--provider`, `--role`, `--model`, `--thinking`, `--json` | One-shot prompt execution |
| `config` | `section?` | Print config or section as JSON |
| `models` | — | Lists available models |
| (none) | — | Starts REPL |

## Contracts

### `main(argv=None) -> int`
- Returns 0 on success
- `run --json` → prints formatted JSON to stdout
- `config` → JSON dump of config or section
- bare invocation → `app.repl()`

## Notes

- `--provider mock` sets `config.general.default_model = "mock/qwen3:8b"`
- stdin fallback: if `run` prompt is empty, reads from stdin
