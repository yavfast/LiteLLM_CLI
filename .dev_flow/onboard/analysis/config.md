# Module Analysis: config

Layer: 0
File: src/llmc/config.py
Status: analyzed

## Purpose

Configuration dataclasses + YAML loader. Provides typed, hierarchical app configuration
with safe defaults that work without any config file.

## Entities

| Name | Type | Description |
|------|------|-------------|
| `GeneralConfig` | dataclass | `default_model`, `token_budget`, `theme`, `auto_save` |
| `ContextConfig` | dataclass | Budget percentages for four context layers |
| `ToolsConfig` | dataclass | `auto_approve`, `shell_timeout`, `output_max_lines` |
| `ModelsConfig` | dataclass | `default_thinking`, model-specific overrides dict |
| `AppConfig` | dataclass | Root config object composing all sections + `providers` dict |
| `load_config(path)` | function | Loads and merges YAML file into `AppConfig` defaults |
| `default_config_path()` | function | Returns `~/.config/llmc/config.yaml` |
| `resolve_model_thinking(config, model)` | function | Resolves `thinking` level for a model from override table |

## Configuration Defaults

| Key | Default |
|-----|---------|
| `general.default_model` | `ollama/qwen3.5:9b` |
| `general.token_budget` | `8192` |
| `context.system_core_pct` | `5` |
| `context.project_state_pct` | `25` |
| `context.topic_context_pct` | `30` |
| `context.active_window_pct` | `40` |
| `tools.shell_timeout` | `30` |
| `tools.output_max_lines` | `50` |
| `models.default_thinking` | `"none"` |

## Contracts

### `load_config(config_path: Path | None) -> AppConfig`
- If path is None or file missing: returns `AppConfig()` defaults silently
- Merges YAML keys recursively into dataclass fields
- Unknown YAML keys are ignored

### `resolve_model_thinking(config, model) -> str`
- Checks overrides table with both canonical form and `github_copilot/` ↔ `github-copilot/` alias
- Falls back to `config.models.default_thinking`

## Merge Rules

`_merge_dataclass(instance, data)`:
- Iterates provided keys; skips keys not in instance
- Recursively merges nested dataclasses
- Sets scalar values directly

## Notes

- `AppConfig.to_dict()` returns fully serializable dict (via `dataclasses.asdict`)
- YAML dependency is optional — `yaml = None` fallback means no YAML = default config only
