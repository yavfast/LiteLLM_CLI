# Validation Report

- Date: 2026-03-18
- Project: llmc
- Status: passed

## Executed checks

1. `python -m unittest discover -s tests -v`
   Result: passed
   Details: standard suite passes cleanly without skipped live integration tests.

2. `python -m llmc --help`
   Result: passed
   Details: CLI help rendered correctly with `run`, `config`, `models` commands.

3. `python -m llmc run "hello world" --provider mock --json`
   Result: passed
   Details: returned clean JSON payload with `response`, `user_meta`, `assistant_meta`, `session_id`, `model`, `thinking`.

4. `python -m llmc run "hello world" --provider mock --thinking low --json`
   Result: passed
   Details: runtime override changed `thinking` from default `none` to `low`.

## Verified implementation areas

- import resolution from repository root;
- src-based package layout;
- JSONL session persistence;
- context scoring and 4-layer assembly;
- parser for slash commands and `@file` references;
- non-interactive run flow;
- mock provider fallback;
- role/context asset loading.
- model thinking configuration and provider propagation.

## Live integration tests

- Manual live scenarios are preserved in `tests/live_integration_flows.py`.
- They are intentionally excluded from standard discovery and should be run explicitly, for example:
   `python -m unittest tests.live_integration_flows -v`
- GitHub Copilot verification details and current auth blocker are documented in `reports/2026-03-18_github_copilot_verification.md`.

## Notes

- `litellm`, `rich`, `prompt_toolkit`, `PyYAML` declared in `pyproject.toml` but runtime falls back safely when these dependencies are unavailable.
- The default model is `mock/qwen3:8b` to keep the first run deterministic in an unconfigured environment.