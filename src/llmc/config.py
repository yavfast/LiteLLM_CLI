from __future__ import annotations

import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    yaml = None


def get_config_dir() -> Path:
    """Return the configuration directory. Respects LLMC_CONFIG_DIR env var."""
    return Path(os.environ.get("LLMC_CONFIG_DIR", str(Path.home() / ".config" / "llmc")))


@dataclass(slots=True)
class GeneralConfig:
    default_model: str = "ollama/qwen3.5:9b"
    token_budget: int = 8192
    theme: str = "dark"
    auto_save: bool = True


@dataclass(slots=True)
class ContextConfig:
    system_core_pct: int = 5
    project_state_pct: int = 25
    topic_context_pct: int = 30
    active_window_pct: int = 40


@dataclass(slots=True)
class ToolsConfig:
    auto_approve: bool = False
    shell_timeout: int = 30
    output_max_lines: int = 50


@dataclass(slots=True)
class ModelsConfig:
    default_thinking: str = "none"
    overrides: dict[str, dict[str, str]] = field(default_factory=dict)


@dataclass(slots=True)
class AppConfig:
    general: GeneralConfig = field(default_factory=GeneralConfig)
    context: ContextConfig = field(default_factory=ContextConfig)
    tools: ToolsConfig = field(default_factory=ToolsConfig)
    models: ModelsConfig = field(default_factory=ModelsConfig)
    providers: dict[str, dict[str, str]] = field(
        default_factory=lambda: {
            "ollama": {"base_url": "http://localhost:11434"},
            "openai": {"api_key": "${OPENAI_API_KEY}"},
            "github_copilot": {
                "token_dir": str(get_config_dir() / "github_copilot"),
            },
        }
    )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _merge_dataclass(instance: Any, data: dict[str, Any]) -> Any:
    for key, value in data.items():
        if not hasattr(instance, key):
            continue
        current = getattr(instance, key)
        if hasattr(current, "__dataclass_fields__") and isinstance(value, dict):
            _merge_dataclass(current, value)
        else:
            setattr(instance, key, value)
    return instance


def default_config_path() -> Path:
    return get_config_dir() / "config.yaml"


def resolve_model_thinking(config: AppConfig, model: str) -> str:
    candidates = [model]
    if model.startswith("github_copilot/"):
        candidates.append(model.replace("github_copilot/", "github-copilot/", 1))
    if model.startswith("github-copilot/"):
        candidates.append(model.replace("github-copilot/", "github_copilot/", 1))
    for candidate in candidates:
        override = config.models.overrides.get(candidate, {})
        thinking = str(override.get("thinking", "")).strip().lower()
        if thinking:
            return thinking
    return str(config.models.default_thinking).strip().lower() or "none"


def load_config(config_path: Path | None = None) -> AppConfig:
    config = AppConfig()
    config_path = config_path or default_config_path()
    if not config_path.exists() or yaml is None:
        return config
    loaded = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    if isinstance(loaded, dict):
        _merge_dataclass(config, loaded)
    return config


def save_config(config: AppConfig, config_path: Path | None = None) -> None:
    """Save user-facing config sections to YAML, merging with existing file.

    Only writes 'general' and 'models' sections to avoid persisting
    runtime-derived values like provider token paths.
    """
    if yaml is None:
        return
    config_path = config_path or default_config_path()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    existing: dict[str, Any] = {}
    if config_path.exists():
        existing = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    # Only persist user-facing sections — not providers/tools/context defaults
    safe_overlay = {
        "general": asdict(config.general),
        "models": asdict(config.models),
    }
    _deep_merge(existing, safe_overlay)
    config_path.write_text(yaml.dump(existing, default_flow_style=False, allow_unicode=True), encoding="utf-8")


def _deep_merge(base: dict, overlay: dict) -> dict:
    """Recursively merge overlay into base, modifying base in place."""
    for key, value in overlay.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base