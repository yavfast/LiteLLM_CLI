from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen


# [SP_LLMC_11_01] Provider authentication registry

from llmc.config import get_config_dir

CREDENTIALS_DIR = get_config_dir() / "credentials"


@dataclass(slots=True)
class ProviderInfo:
    name: str
    prefix: str
    auth_type: str  # "none" | "api_key" | "oauth"
    env_key: str = ""
    key_file: str = ""
    display_name: str = ""

    def label(self) -> str:
        return self.display_name or self.name


PROVIDERS: list[ProviderInfo] = [
    ProviderInfo(
        name="ollama", prefix="ollama/", auth_type="none",
        display_name="Ollama (local)",
    ),
    ProviderInfo(
        name="openai", prefix="openai/", auth_type="api_key",
        env_key="OPENAI_API_KEY", key_file="openai.key",
        display_name="OpenAI",
    ),
    ProviderInfo(
        name="anthropic", prefix="anthropic/", auth_type="api_key",
        env_key="ANTHROPIC_API_KEY", key_file="anthropic.key",
        display_name="Anthropic",
    ),
    ProviderInfo(
        name="github_copilot", prefix="github_copilot/", auth_type="oauth",
        display_name="GitHub Copilot",
    ),
]


def provider_for_model(model: str) -> ProviderInfo | None:
    """Find the provider that owns a given model string."""
    for p in PROVIDERS:
        if model.startswith(p.prefix):
            return p
    return None


def current_provider_name(model: str) -> str:
    p = provider_for_model(model)
    return p.name if p else model.split("/", 1)[0]


# --- Credential storage ---

def _ensure_credentials_dir() -> Path:
    CREDENTIALS_DIR.mkdir(parents=True, exist_ok=True)
    return CREDENTIALS_DIR


def load_stored_key(provider: ProviderInfo) -> str:
    """Load a stored API key from file, return empty string if absent."""
    if not provider.key_file:
        return ""
    key_path = CREDENTIALS_DIR / provider.key_file
    if key_path.is_file():
        return key_path.read_text(encoding="utf-8").strip()
    return ""


def save_api_key(provider: ProviderInfo, key: str) -> None:
    """Persist an API key to the credentials directory."""
    if not provider.key_file:
        return
    _ensure_credentials_dir()
    key_path = CREDENTIALS_DIR / provider.key_file
    key_path.write_text(key.strip(), encoding="utf-8")


def apply_stored_credentials() -> None:
    """Load all stored API keys and set them as env vars (without overwrite)."""
    for p in PROVIDERS:
        if p.auth_type == "api_key" and p.env_key:
            stored = load_stored_key(p)
            if stored:
                os.environ.setdefault(p.env_key, stored)


# --- Authentication checks ---

def is_authenticated(provider: ProviderInfo) -> bool:
    """Check whether the provider has usable credentials."""
    if provider.auth_type == "none":
        return True
    if provider.auth_type == "api_key":
        return bool(os.environ.get(provider.env_key) or load_stored_key(provider))
    if provider.auth_type == "oauth":
        return _has_copilot_token()
    return False


def _has_copilot_token() -> bool:
    token_dir = os.environ.get(
        "GITHUB_COPILOT_TOKEN_DIR",
        str(get_config_dir() / "github_copilot"),
    )
    token_path = Path(token_dir) / "access-token"
    return token_path.is_file() and bool(token_path.read_text(encoding="utf-8").strip())


# --- Authentication flows ---

def authenticate_api_key(provider: ProviderInfo, key: str) -> None:
    """Store an API key and set it in the environment."""
    save_api_key(provider, key)
    if provider.env_key:
        os.environ[provider.env_key] = key.strip()


_GITHUB_CLIENT_ID = "Iv1.b507a08c87ecfe98"
_GITHUB_DEVICE_CODE_URL = "https://github.com/login/device/code"
_GITHUB_ACCESS_TOKEN_URL = "https://github.com/login/oauth/access_token"
_GITHUB_API_KEY_URL = "https://api.github.com/copilot_internal/v2/token"


def _copilot_token_dir() -> str:
    return os.environ.get(
        "GITHUB_COPILOT_TOKEN_DIR",
        str(get_config_dir() / "github_copilot"),
    )


def authenticate_oauth_copilot(print_fn: Any = print) -> tuple[bool, str]:
    """Run the GitHub Copilot OAuth device flow with explicit UI output.

    Returns (success, message).
    """
    token_dir = _copilot_token_dir()
    Path(token_dir).mkdir(parents=True, exist_ok=True)

    # Step 1: Request device code
    try:
        device_resp = _github_post(_GITHUB_DEVICE_CODE_URL, {
            "client_id": _GITHUB_CLIENT_ID,
            "scope": "read:user",
        })
    except Exception as exc:
        return False, f"Failed to get device code: {exc}"

    user_code = device_resp.get("user_code", "")
    verification_uri = device_resp.get("verification_uri", "https://github.com/login/device")
    device_code = device_resp.get("device_code", "")
    interval = int(device_resp.get("interval", 5))

    if not device_code or not user_code:
        return False, f"Invalid device code response: {device_resp}"

    # Step 2: Show code and link to user
    print_fn(f"Open:  {verification_uri}")
    print_fn(f"Code:  {user_code}")
    print_fn("Waiting for authorization...")

    # Step 3: Poll for access token
    import time
    for _ in range(24):  # 2 minutes max
        time.sleep(interval)
        try:
            token_resp = _github_post(_GITHUB_ACCESS_TOKEN_URL, {
                "client_id": _GITHUB_CLIENT_ID,
                "device_code": device_code,
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            })
        except Exception:
            continue

        access_token = token_resp.get("access_token")
        if access_token:
            # Save access token
            token_path = Path(token_dir) / "access-token"
            token_path.write_text(access_token, encoding="utf-8")
            # Step 4: Fetch Copilot API key to verify
            ok, msg = _fetch_copilot_api_key(access_token, token_dir)
            if ok:
                return True, "GitHub Copilot authenticated successfully"
            return False, msg

        error = token_resp.get("error", "")
        if error == "authorization_pending":
            continue
        if error == "slow_down":
            interval += 2
            continue
        if error in ("expired_token", "access_denied"):
            return False, f"Authorization failed: {error}"

    return False, "Timed out waiting for authorization (2 minutes)"


def _fetch_copilot_api_key(access_token: str, token_dir: str) -> tuple[bool, str]:
    """Exchange GitHub access token for a Copilot API key."""
    try:
        req = Request(
            _GITHUB_API_KEY_URL,
            headers={
                "Authorization": f"token {access_token}",
                "Accept": "application/json",
                "Editor-Version": "vscode/1.95.0",
                "Editor-Plugin-Version": "copilot-chat/0.26.7",
                "User-Agent": "GitHubCopilotChat/0.26.7",
            },
            method="GET",
        )
        with urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
        if "token" not in data:
            return False, f"Copilot API key response missing 'token': {data}"
        api_key_path = Path(token_dir) / "api-key.json"
        api_key_path.write_text(json.dumps(data), encoding="utf-8")
        return True, "ok"
    except Exception as exc:
        return False, f"Failed to get Copilot API key: {exc}"


def _github_post(url: str, data: dict) -> dict:
    """POST JSON to GitHub API and return parsed response."""
    body = json.dumps(data).encode("utf-8")
    req = Request(
        url,
        data=body,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urlopen(req, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def refresh_copilot_token(print_fn: Any = print) -> tuple[bool, str]:
    """Force-refresh the Copilot OAuth token by deleting cached tokens and re-running flow."""
    token_dir = _copilot_token_dir()
    for fname in ("access-token", "api-key.json"):
        path = Path(token_dir) / fname
        if path.is_file():
            path.unlink()
    return authenticate_oauth_copilot(print_fn)


# --- Model listing ---

def list_provider_models(provider: ProviderInfo, config_providers: dict[str, dict[str, str]] | None = None) -> list[str]:
    """List available models for a provider using real sources."""
    if provider.name == "ollama":
        return _list_ollama_models(config_providers)
    if provider.name == "openai":
        return _list_openai_models()
    if provider.name == "anthropic":
        return _list_anthropic_models()
    if provider.name == "github_copilot":
        return _list_copilot_models()
    # Fallback: try litellm.models_by_provider
    return _list_from_litellm_registry(provider.name)


_NON_CHAT_KEYWORDS = (
    "dall-e", "tts", "whisper", "text-embedding", "moderation",
    "davinci-", "babbage-", "ada-", "curie-",
    "gpt-image", "image", "realtime", "codex-mini",
    "sora", "audio", "transcribe", "container",
)
_DIMENSION_RE_PREFIX = re.compile(r"^\d+")


def _list_from_litellm_registry(provider_name: str, filter_chat: bool = False) -> list[str]:
    """Get model list from litellm.models_by_provider registry."""
    try:
        import litellm  # type: ignore[import-not-found]
        models = litellm.models_by_provider.get(provider_name, [])
        if filter_chat:
            models = [m for m in models if _is_chat_model(m)]
        return sorted(models)
    except ImportError:
        return []


def _is_chat_model(name: str) -> bool:
    """Filter out non-chat models (image, audio, embedding, etc.)."""
    lower = name.lower()
    if _DIMENSION_RE_PREFIX.match(lower):
        return False
    return not any(kw in lower for kw in _NON_CHAT_KEYWORDS)


def _list_ollama_models(config_providers: dict[str, dict[str, str]] | None = None) -> list[str]:
    """List models from running Ollama server via /api/tags."""
    ollama_cfg = (config_providers or {}).get("ollama", {})
    base_url = ollama_cfg.get("base_url", "http://localhost:11434")
    try:
        req = Request(f"{base_url}/api/tags", method="GET")
        with urlopen(req, timeout=3) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return [item["name"] for item in payload.get("models", [])]
    except Exception:
        return []


def _list_openai_models() -> list[str]:
    """List models from OpenAI /v1/models API, fallback to litellm registry."""
    api_key = os.environ.get("OPENAI_API_KEY") or load_stored_key(
        next((p for p in PROVIDERS if p.name == "openai"), ProviderInfo(name="", prefix="", auth_type=""))
    )
    if api_key:
        try:
            req = Request(
                "https://api.openai.com/v1/models",
                headers={"Authorization": f"Bearer {api_key}"},
                method="GET",
            )
            with urlopen(req, timeout=5) as response:
                payload = json.loads(response.read().decode("utf-8"))
            return sorted(item["id"] for item in payload.get("data", []))
        except Exception:
            pass
    return _list_from_litellm_registry("openai", filter_chat=True)


def _list_anthropic_models() -> list[str]:
    """List models from Anthropic /v1/models API, fallback to litellm registry."""
    api_key = os.environ.get("ANTHROPIC_API_KEY") or load_stored_key(
        next((p for p in PROVIDERS if p.name == "anthropic"), ProviderInfo(name="", prefix="", auth_type=""))
    )
    if api_key:
        try:
            req = Request(
                "https://api.anthropic.com/v1/models",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                },
                method="GET",
            )
            with urlopen(req, timeout=5) as response:
                payload = json.loads(response.read().decode("utf-8"))
            return sorted(item["id"] for item in payload.get("data", []))
        except Exception:
            pass
    return _list_from_litellm_registry("anthropic")


def _list_copilot_models() -> list[str]:
    """List GitHub Copilot models from litellm.models_by_provider registry."""
    models = _list_from_litellm_registry("github_copilot")
    # Strip provider prefix — the interactive flow adds it back
    prefix = "github_copilot/"
    return [m.removeprefix(prefix) for m in models]


# --- Ollama URL management ---

def get_ollama_base_url(config_providers: dict[str, dict[str, str]] | None = None) -> str:
    return (config_providers or {}).get("ollama", {}).get("base_url", "http://localhost:11434")
