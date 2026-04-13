# llmc Runtime Specification

Status: active
Specification-ID: SP_LLMC_01_01
Version: v1
Last-Updated: 2026-03-24
Concept: [llmc_runtime.concept.md](./llmc_runtime.concept.md)

## 1. Scope

This specification describes the currently implemented Python runtime in [src/llmc](./../src/llmc). It is intentionally descriptive of the existing system, not aspirational.

## 2. Core Entities

### [SP_LLMC_01_01] MessageMeta

Source: [src/llmc/models.py](./../src/llmc/models.py)

Fields:
- `tags: list[str]`
- `summary: str`
- `scores: ContentScores` — content evaluation (always has `value`, optional detailed fields)
- `context: str`
- `tag_scores: dict[str, float]`

`ContentScores` structure:
- `value: float` (0.0–1.0) — mandatory universal relevance indicator
- 17 optional detailed fields (each 0.0–1.0, only filled when relevant):
  - Quality: `credibility`, `completeness`, `timeliness`, `accuracy`
  - Presentation: `objectivity`, `conciseness`, `clarity`, `structure`
  - Impact: `significance`, `urgency`, `originality`, `contextuality`
  - Ethics: `bias_free`, `anti_clickbait`, `practical_utility`
  - Verification: `authority`, `verifiability`
- `importance` property: uses detailed composite when available, falls back to `value`

Normalization rules:
- missing payload becomes an empty metadata object
- `scores` accepts a dict; `value` is always required, other fields are optional
- legacy `importance` (float or named value) is mapped to `value` + all composite fields for backward compat
- `tag_scores` values are coerced to float where possible
- invalid score values fall back to `0.0`
- serialization is sparse: `to_dict()` emits `value` + only non-zero detailed fields

Invariants:
- `tags` must serialize as strings
- `summary` must always be present, even if synthesized
- `scores.value` must always be present as a float after parsing

### [SP_LLMC_01_02] Message

Source: [src/llmc/models.py](./../src/llmc/models.py)

Fields:
- `role: str`
- `content: str`
- `meta: MessageMeta`
- `ts: str`
- `pinned: bool`
- `token_count: int`
- `summary_only: bool`

Behavior:
- `token_count` is computed on initialization when not explicitly supplied
- messages serialize to JSONL-safe dictionaries via `to_record()`
- messages deserialize via `from_record()` with metadata normalization

### [SP_LLMC_01_03] ContextAssembly

Fields:
- `token_budget: int`
- `layers: list[ContextLayer]`
- `active_tags: list[str]`

Contract:
- `total_tokens` returns the sum of layer token counts
- `to_prompt()` renders active tags followed by named layer blocks

### [SP_LLMC_01_04] AppConfig

Source: [src/llmc/config.py](./../src/llmc/config.py)

Sections:
- `general`
- `tools`
- `models`
- `providers`

Defaults:
- `general.default_model = ollama/qwen3.5:9b`
- `general.token_budget = 8192`
- shell timeout `30`

Merge rules:
- unknown keys in YAML are ignored
- nested dataclasses are recursively overlaid
- missing config file returns defaults without error

## 3. Input Parsing Contracts

### [SP_LLMC_02_01] User input parsing

Source: [src/llmc/parser.py](./../src/llmc/parser.py)

Rules:
- input starting with `/` is parsed as a slash command using `shlex`
- `@path` tokens are extracted as file references
- the remaining text is preserved as user message text

### [SP_LLMC_02_02] Tag inference

Rules:
- hashtags matching `#[a-zA-Z0-9_\-/]+` are preserved
- keyword tags are inferred from known words such as `bug`, `review`, `test`, `architecture`
- file references contribute extension-based tags such as `#python`, `#docs`, `#config`
- if no tags are discovered, `#general` is injected

## 4. Context Assembly Contracts

### [SP_LLMC_03_01] Layer composition

Source: [src/llmc/context.py](./../src/llmc/context.py)

Order is fixed:
1. `system_core`
2. `project_state`
3. `topic_context`
4. `active_window`

Each layer provides its full content. `topic_context` is bounded to the top 8 scored messages; `active_window` to the last 6 messages. There is no per-layer percentage budget allocation.

### [SP_LLMC_03_02] Message scoring

The runtime scores candidate topic-context messages using:
- freshness decay from message age (exponential, 72h half-life)
- inferred tag relevance using `tag_scores` or tag membership
- importance from `ContentScores` (composite of detailed scores, or `value` fallback)
- keyword overlap between query and candidate message
- context boost when `context == project:default`

Effective formula:
- `score = 0.15 * freshness + 0.40 * tag_relevance + 0.15 * keyword_overlap + 0.30 * importance + context_boost`

### [SP_LLMC_03_03] Persistent project state loading

Project state is loaded from:
- `contexts/projects/default/_state.md`
- `contexts/projects/default/architecture.md`
- `contexts/projects/default/skills/*.md`

Behavior:
- `_state.md` and `architecture.md` are always eligible
- skill files are included preferentially when their content matches current tags

### [SP_LLMC_03_04] Context promotion

Only assistant messages with `importance >= 0.6` are promoted into markdown context files.
Topic files additionally require matching `tag_score >= 0.5` and current-tags membership.

Outputs:
- project summary append to `contexts/projects/default/_state.md`
- topic summary append to `contexts/topics/{tag}.md` for simple hash tags without `:`

## 5. Runtime Flow Contracts

### [SP_LLMC_04_01] Non-command request flow

Source: [src/llmc/app.py](./../src/llmc/app.py)

Required sequence:
1. parse input
2. expand referenced files and directories
3. collect preflight tool context for obvious live-data requests
4. load session messages
5. infer current tags
6. assemble context
7. build final prompt
8. resolve provider
9. execute provider call
10. parse structured response
11. append user and assistant messages to storage
12. update persistent contexts
13. return response payload and optional context rendering

### [SP_LLMC_04_02] Prompt construction

The prompt must include (in order):
- rendered context assembly
- an `INSTRUCTIONS:` block requiring JSON with `user_meta`, `assistant_meta`, `response`
- `AVAILABLE_TOOLS` list
- `CONVERSATION_HISTORY` block (last 6 messages serialized as `TURN_USER` / `TURN_ASSISTANT`)
- `META_DATA` block — structured metadata injected before the user message:
  - `current_datetime` — current local date, time, timezone, and weekday (always present)
  - extensible: additional metadata entries may be added here in the future
- `USER_MESSAGE`

### [SP_LLMC_04_03] File reference expansion

Behavior:
- file refs expand to the full file content with a `--- FILE ... ---` header
- directory refs expand to directory listings with a `--- DIRECTORY ... ---` header
- missing refs expand to `--- MISSING ... ---`

## 6. Provider Contracts

### [SP_LLMC_05_01] Provider abstraction

Source: [src/llmc/providers.py](./../src/llmc/providers.py)

Every provider must implement:
- `complete(...) -> ProviderResult`
- `list_models() -> list[str]`

### [SP_LLMC_05_02] Provider resolution

Behavior:
- `resolve_provider` requires `litellm` to be installed
- raises `RuntimeError` with install instructions if `litellm` is not available

### [SP_LLMC_05_03] LiteLLMRuntimeProvider

Behavior:
- converts the final prompt into `system` and `user` messages when possible
- passes `reasoning_effort` unless the requested thinking mode is `default`
- supports tool-calling loops for up to eight rounds
- retries once without tools if the first tool-enabled response is blank and contains no tool calls
- deduplicates tool calls within a single `complete()` invocation by `(name, canonical-args-JSON)`
  for the whitelisted idempotent tools (`web_search_tavily`, `system_status`, `current_datetime`);
  repeat calls reuse the cached result and traces mark them with `cached: true`. Mutable tools
  (e.g. `shell_execute`) are never deduped — a repeated call may be the user's intent.

Failure mode:
- if tool-calling never converges, returns plain text `Tool-calling loop exceeded max rounds`

### [SP_LLMC_05_04] Structured response parsing

`parse_structured_response()` must:
- strip fenced JSON wrappers when present
- parse valid JSON and coerce metadata fields
- synthesize fallback metadata when JSON parsing fails
- guarantee a non-empty assistant `response` string, using `(empty response)` if needed

## 7. Tool Contracts

### [SP_LLMC_06_01] Tool registry

Source: [src/llmc/tools.py](./../src/llmc/tools.py)

`ToolRegistry.default(root_dir)` registers:
- `web_search_tavily`
- `system_status`
- `shell_execute`

### [SP_LLMC_06_02] web_search_tavily

Inputs:
- `query: str`
- `topic: general|news`
- `max_results: int`

Behavior:
- returns an error payload when `TAVILY_API_KEY` is absent
- normalizes Tavily results to title, url, content, and score fields

### [SP_LLMC_06_03] system_status

Inputs:
- `scope: summary|cpu|memory|storage|full`

Behavior:
- inspects disk usage under the repository root
- reads Linux memory information from `/proc/meminfo` when available
- returns scoped subsets for `cpu`, `memory`, and `storage`

### [SP_LLMC_06_04] shell execution

`ShellTool.run(command)`:
- runs in the repository root
- captures stdout and stderr
- enforces timeout from config
- trims output to configured line count

### [SP_LLMC_06_05] shell_execute (builtin tool)

Inputs:
- `command: str` — the shell command to execute

Behavior:
- delegates to `ShellTool` for actual execution
- returns `ok: bool` based on exit code (0 = success)
- returns `exit_code`, `stdout`, `stderr`
- returns error payload when command is empty
- runs in the repository root with configured timeout and output line limit

## 8. Session Storage Contracts

### [SP_LLMC_07_01] Session resolution

Source: [src/llmc/storage.py](./../src/llmc/storage.py)

Rules:
- a requested session is reused if its file already exists
- otherwise the newest existing `.jsonl` file **from the current UTC date** becomes the active session
- sessions from previous UTC dates are never auto-resumed — a new session is created instead
- if no sessions exist for today, a new one is created

Session filenames follow the `YYYY-MM-DD-HH-MM` slug format, so the UTC date prefix
is compared via a `YYYY-MM-DD-*.jsonl` glob.

### [SP_LLMC_07_02] JSONL persistence

Every line in a session file must be a serialized `Message` record.

### [SP_LLMC_07_03] Compaction

Compaction preserves:
- the last `N` messages
- all pinned historical messages

Other historical messages are rewritten as `summary_only=True` messages whose content is the summary text.

## 9. Role and Delegation Contracts

### [SP_LLMC_08_01] Role discovery

Source: [src/llmc/roles.py](./../src/llmc/roles.py)

Rules:
- roles are loaded from `roles/*.ai.md`
- matching optional context files are resolved from `roles/_contexts/{name}.context.md`

### [SP_LLMC_08_02] Role selection

Heuristics:
- tags intersecting `#review` or `#bug` map to `code_reviewer`
- tags intersecting `#architecture` or `#docs` map to `researcher`
- tags intersecting `#refactor` or `#code` map to `refactorer`
- fallback role is `researcher`

### [SP_LLMC_08_03] Subagent execution

Source: [src/llmc/subagents.py](./../src/llmc/subagents.py)

Contract:
- subagent execution is a subprocess call to `python -m llmc run ... --json`
- role is selected by tag resolution
- non-zero subprocess exit returns a human-readable error string
- invalid JSON output falls back to raw stdout

## 10. Commands and User Surface

### [SP_LLMC_09_01] CLI commands

Source: [src/llmc/cli.py](./../src/llmc/cli.py)

Supported subcommands:
- `run`
- `config`
- `models`
- bare invocation enters REPL

### [SP_LLMC_09_02] Slash commands

Supported runtime commands in [src/llmc/app.py](./../src/llmc/app.py):
- `/help`
- `/exit`
- `/model`
- `/thinking`
- `/models`
- `/compact`
- `/clear`
- `/context`
- `/shell`
- `/delegate`
- `/web`
- `/status`

## 11. Provider Authentication Contracts

### [SP_LLMC_11_01] Provider registry

Source: [src/llmc/auth.py](./../src/llmc/auth.py)

Registered providers:

| Provider | Prefix | Auth type | Credential storage |
|----------|--------|-----------|--------------------|
| ollama | `ollama/` | none | — |
| openai | `openai/` | api_key | `~/.config/llmc/credentials/openai.key` |
| anthropic | `anthropic/` | api_key | `~/.config/llmc/credentials/anthropic.key` |
| github_copilot | `github_copilot/` | oauth | `~/.config/llmc/github_copilot/access-token` |

### [SP_LLMC_11_02] Interactive `/model` flow

When `/model` is invoked without arguments:
1. Display numbered provider list with current provider marked
2. Authenticate if needed (prompt API key or run OAuth device flow)
3. For ollama — offer to change base URL
4. Display available models for the selected provider
5. Switch to selected model

When invoked with arguments: direct switch (existing behavior preserved).

### [SP_LLMC_11_03] Credential persistence

API keys are stored in `~/.config/llmc/credentials/<provider>.key`.
OAuth tokens are managed by LiteLLM authenticator in `~/.config/llmc/github_copilot/`.
Stored credentials are loaded into env vars on provider resolution (without overwrite).

### [SP_LLMC_11_04] Auth error recovery

On authentication error during `litellm.completion()` for `github_copilot/` models:
- Delete stale tokens (`access-token`, `api-key.json`)
- Re-run OAuth device flow
- Retry the completion call once
- If retry fails, propagate the original error

## 12. Error Handling

### [SP_LLMC_12_01] Expected fallback behavior

The runtime must continue operating when any of the following occur:
- user config is absent
- Tavily credentials are absent
- provider output is not valid JSON
- individual referenced files do not exist

### [SP_LLMC_12_02] Non-goals of current error handling

The runtime does not currently guarantee:
- recovery from malformed existing JSONL lines
- schema validation for role markdown
- sandboxed shell execution

## 13. Verification Evidence

Implemented tests relevant to this specification include:
- [tests/test_cli.py](./../tests/test_cli.py)
- [tests/test_context.py](./../tests/test_context.py)
- [tests/test_provider_tools.py](./../tests/test_provider_tools.py)
- [tests/test_storage.py](./../tests/test_storage.py)
- [tests/test_models.py](./../tests/test_models.py)
- [tests/test_auth.py](./../tests/test_auth.py)
- [tests/test_github_copilot.py](./../tests/test_github_copilot.py)

## 14. Changelog

- 2026-04-13: SP_LLMC_05_03 updated — LiteLLMRuntimeProvider dedupes identical tool calls within one `complete()` invocation to avoid redundant web/shell/disk requests.
- 2026-04-13: SP_LLMC_07_01 updated — auto-resume restricted to sessions from the current UTC date; stale-date files start a fresh session.
- 2026-04-13: Removed ContextConfig and per-layer percentage budgets. SP_LLMC_01_04 and SP_LLMC_03_01 updated accordingly.
- 2026-04-08: Removed MockProvider; litellm is now required. Updated MessageMeta to use ContentScores with mandatory `value` field and optional detailed scores. Updated scoring formula and context promotion thresholds.
- 2026-03-30: Added SP_LLMC_11 — provider authentication, interactive `/model`, credential persistence, auth error recovery.
- 2026-03-24: Created reverse-engineered runtime specification during `dev-flow onboard`.