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

Source: [src/llmc/tools.py](./../src/llmc/tools.py) — target layout: `src/llmc/tools/` package (see [C_LLMC_02_07](./llmc_runtime.concept.md)).

Purpose: a single authoritative index of tools consumed by both integration modes ([SP_LLMC_04_02] `AVAILABLE_TOOLS`, [SP_LLMC_05_03] provider loop) and by explicit surface commands (`/web`, `/status`). Nothing outside the registry may maintain a parallel tool list.

Registry entry fields:
| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| `name` | str | yes | unique, `[a-z][a-z0-9_]*` | canonical tool name |
| `schema` | dict | yes | valid OpenAI-style tool schema; `function.name == name` | provider-loop schema |
| `execute` | callable(arguments: dict) -> dict | yes | must return `{"ok": bool, ...}` | runtime handler |
| `idempotent` | bool | yes | default `False` | enables dedup by [SP_LLMC_05_03] |
| `module` | str | yes | dotted import path | origin module for introspection |

`ToolRegistry.default(root_dir)` behavior:
- constructs a `RuntimeContext(root_dir, config, env)` carrier
- triggers auto-discovery ([SP_LLMC_06_07]) which imports every submodule under the `llmc.tools` package
- each imported module self-registers via [SP_LLMC_06_06]
- registry returns all registered tools ready for use

Current registered tools (at time of writing): `web_search_tavily`, `system_status`, `shell_execute`, `current_datetime`. The set is observable via `registry.names()` — consumers must not hard-code it.

Lookup contract:
- `registry.get(name) -> BuiltinTool | None`
- `registry.schemas() -> list[dict]` — stable ordering by registration order
- `registry.names() -> list[str]`
- `registry.execute(name, arguments) -> dict` — returns `{"ok": False, "error": "Unknown tool: <name>", "tool": name}` for unknown names

Invariants:
- exactly one tool per name; duplicate names raise `DuplicateToolError` at registration time ([SP_LLMC_06_06])
- `idempotent` flag is declared by the tool, not inferred — dedup logic in [SP_LLMC_05_03] uses it directly
- registry population is complete after `ToolRegistry.default(root_dir)` returns; no post-hoc registration from unrelated call sites

Errors:
| Code | Condition | Guidance |
|------|-----------|----------|
| `DuplicateToolError` | two modules register the same name | raised at import; fail fast |
| `UnknownToolError` (soft) | `registry.execute` called with unregistered name | returned inside execution result, not raised |

### [SP_LLMC_06_02] web_search_tavily

Inputs:
- `query: str`
- `topic: general|news`
- `max_results: int` — **default `1`**, clamped to `[1, 10]`. The schema
  description explicitly instructs the LLM to refine the query instead of
  raising `max_results` when a single result is insufficient. This is an
  intentional guardrail against runaway context consumption ([R_ARCH_07],
  [C_LLMC_01_06]).

Behavior:
- returns an error payload when `TAVILY_API_KEY` is absent
- normalizes Tavily results to title, url, content, and score fields
- missing `max_results` uses the default (`1`); unlikely-but-possible falsy
  values (`0`, empty string) also fall back to `1`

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

### [SP_LLMC_06_06] Tool registration decorator

> Implements: [C_LLMC_02_07](./llmc_runtime.concept.md)

Purpose: declaration entry point used by each tool module to publish itself into [SP_LLMC_06_01].

Decorator contract (abstract signature):

    register_tool(
        name: str,
        *,
        idempotent: bool = False,
        factory: (ctx: RuntimeContext) -> BuiltinTool,
    ) -> BuiltinTool

Parameters:
| Parameter | Type | Required | Constraints | Description |
|-----------|------|----------|-------------|-------------|
| `name` | str | yes | matches entry `name` regex in [SP_LLMC_06_01] | canonical tool name |
| `idempotent` | bool | no | default `False` | propagated to registry entry; drives [SP_LLMC_05_03] dedup |
| `factory` | callable | yes | returns a `BuiltinTool` whose `.name == name` | receives `RuntimeContext` on first instantiation |

`RuntimeContext` fields (minimum):
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `root_dir` | path | yes | repository root, same as used by `ShellTool` |
| `config` | AppConfig | yes | runtime config snapshot |
| `env` | mapping[str, str] | yes | read-only env for credential lookup (e.g. `TAVILY_API_KEY`) |

Behavior:
- application at module import time attaches `(name, factory, idempotent, module)` to the registry
- factory invocation is deferred until first `ToolRegistry.default(root_dir)` call — allows tools to be registered without eagerly constructing their runtime state
- re-importing a module does not duplicate the entry (dedup by `(module, name)` on registration)
- factory exceptions propagate from `ToolRegistry.default(...)` — a broken tool fails the entire registry build, making the failure visible at startup

Invariants:
- `factory(ctx).name == name`, validated on first instantiation; mismatch raises `ToolRegistrationError`
- factory is pure with respect to process state — given the same `ctx`, constructs an equivalent tool instance

Errors:
| Code | Condition | Guidance |
|------|-----------|----------|
| `DuplicateToolError` | two distinct modules register the same `name` | import-time fail; rename or remove one |
| `ToolRegistrationError` | factory output name mismatch, or factory raises at instantiation | surfaces at `ToolRegistry.default()` call |

Verification:
- a module with `@register_tool(...)` on an importable object causes `ToolRegistry.default(root_dir)` output to contain that name
- two modules registering `"foo"` → `DuplicateToolError` at import
- `current_datetime`, `web_search_tavily`, `system_status`, `shell_execute` all migrate to this mechanism — registry `names()` remains stable across the migration

### [SP_LLMC_06_07] Tool auto-discovery

> Implements: [C_LLMC_02_07](./llmc_runtime.concept.md)

Purpose: deterministic enumeration of tool modules so the registry does not depend on hand-curated imports.

Behavior:
- `ToolRegistry.default(root_dir)` walks `llmc.tools` package using package metadata (e.g. `pkgutil.walk_packages(llmc.tools.__path__)`)
- submodules whose name starts with `_` are skipped (reserved for internals like `_registry`)
- each surviving submodule is imported exactly once per process
- discovery is idempotent: repeated calls do not re-import or re-register

Invariants:
- discovery order equals alphabetical import order — `registry.schemas()` output is deterministic across runs
- module import failures surface immediately (no silent skip)

Errors:
| Code | Condition | Guidance |
|------|-----------|----------|
| `ImportError` | a tool module fails to import | not caught; fail fast so broken tools are visible |

Verification:
- placing a new module `src/llmc/tools/<name>.py` with `@register_tool(...)` causes that tool to appear in `ToolRegistry.default(...).names()` without any additional edits
- `tools/_registry.py` (internal) does not appear as a tool
- removing a tool module removes it from `names()` and from `AVAILABLE_TOOLS` in the prompt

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

All user-invocable commands — CLI subcommands, REPL slash commands, and
(incoming) TUI commands — derive from a single command registry
([SP_LLMC_09_03]). Surface-specific behavior (argparse for CLI, slash-prefix
dispatch for REPL, keybindings for TUI) is surface concern; *command
identity and handler binding* is the registry's.

### [SP_LLMC_09_01] CLI commands

Source: [src/llmc/cli.py](./../src/llmc/cli.py)

CLI subcommand surface is derived from `CommandRegistry.by_scope("cli")` ([SP_LLMC_09_03]):
- `run` — scope `{cli}`, executes a single prompt
- `config` — scope `{cli}`, prints configuration
- `models` — scope `{cli, repl}`, lists models
- bare invocation enters the REPL loop (not a command; stays hand-wired)

Constraints:
- the CLI does not maintain its own subcommand list; any subcommand added must appear in the registry with the `cli` scope bit set
- argparse configuration (help text, defaults, nargs) is either read from the `CommandDef` or declared alongside it in a surface adapter, never duplicated from `help`

### [SP_LLMC_09_02] Slash commands

Source: [src/llmc/app.py](./../src/llmc/app.py)

REPL slash commands are derived from `CommandRegistry.by_scope("repl")` ([SP_LLMC_09_03]):
- `/help`, `/exit`, `/model`, `/thinking`, `/models`, `/compact`, `/clear`, `/context`, `/shell`, `/delegate`, `/delegate-multi`, `/web`, `/status`

Dispatcher contract:
- after `shlex`-based parsing ([SP_LLMC_02_01]) yields `(command_name, args)`, the REPL dispatcher looks the name up via `CommandRegistry.get(command_name)`
- on miss: returns `CommandOutcome(message="Unknown command: /{command_name}")` — existing behavior preserved
- on hit: invokes the registered handler with the parsed args
- `/help` output is produced by rendering `CommandRegistry.help_lines(scope="repl")`, not a hand-maintained string

Aliases: aliases participate in lookup on equal footing with `name`. Adding an alias is a one-line change to the `CommandDef` and is automatically visible in completion, `/help`, and dispatch.

### [SP_LLMC_09_03] Command registry

> Implements: [C_LLMC_02_08](./llmc_runtime.concept.md)

Purpose: single declarative index of user-invocable commands across CLI, REPL, and TUI surfaces. Each surface reads the same list and filters by scope.

#### Data structure — `CommandDef`

| Field | Type | Required | Default | Constraints | Description |
|-------|------|----------|---------|-------------|-------------|
| `name` | str | yes | — | `[a-z][a-z0-9_-]*`, no leading `/` | canonical command name |
| `aliases` | list[str] | no | `[]` | same regex as `name` | alternative invocation names |
| `handler` | callable(args: list[str]) -> CommandOutcome | yes | — | stable signature across surfaces | command implementation |
| `help` | str | yes | — | 1..120 chars, single line | short help line rendered in `/help` and argparse `help=` |
| `usage` | str | no | — | up to 200 chars | longer usage hint for invalid-args responses |
| `completer` | Completer | no | `None` | prompt_toolkit-compatible | argument completion for REPL/TUI |
| `scopes` | frozenset[str] | yes | `frozenset({"cli","repl","tui"})` | subset of `{cli, repl, tui}` | surfaces where the command is visible |
| `dangerous` | bool | no | `False` | — | informational flag (`/shell`) — surfaces may request approval; not a security boundary |

Invariants:
- `name` and all `aliases` are globally unique across the registry (combined namespace)
- `handler` signature is identical across surfaces — no surface-specific wrapping of arg parsing
- `scopes` contains at least one element
- `help` does not include the `/` prefix (surface-specific decoration)

#### Registration contract

Commands are registered via a decorator applied to the handler function, or via explicit `CommandRegistry.register(CommandDef(...))` calls in a single declaration module (`src/llmc/commands.py`). The declarative module approach is preferred for the initial migration — it makes the command set trivial to review in one place.

Re-registration of the same `name` or alias raises `DuplicateCommandError` at import; this fails fast during startup rather than producing silent shadowing.

#### Lookup contract

| Operation | Signature | Behavior |
|-----------|-----------|----------|
| `get` | `get(name_or_alias: str) -> CommandDef \| None` | case-sensitive lookup; scope is not filtered |
| `by_scope` | `by_scope(scope: str) -> list[CommandDef]` | returns commands whose `scopes` contain the given surface; ordered by registration |
| `help_lines` | `help_lines(scope: str) -> list[str]` | renders `/{name} [alias, ...] — {help}` lines for surface; no colors, no prefix decoration |
| `completer` | `completer(scope: str) -> Completer` | composes a completer over all in-scope command names + delegates argument completion to each `CommandDef.completer` |

#### Errors

| Code | Condition | Guidance |
|------|-----------|----------|
| `DuplicateCommandError` | two registrations collide on `name` or `alias` | raised at import; rename one |
| `UnknownCommandError` (soft) | `get()` returns `None` | surfaces respond with `Unknown command: /{name}`; not raised |
| `InvalidScopeError` | `scopes` ⊄ `{cli, repl, tui}` or empty | raised at registration |

#### Verification criteria

| Scenario | Input | Expected outcome |
|----------|-------|------------------|
| Command appears on all intended surfaces | `CommandDef(scopes={"cli","repl","tui"})` | visible in CLI argparse, REPL slash dispatch, TUI command list |
| Scope narrowing | `CommandDef(scopes={"repl"})` | visible in REPL only; absent from `/llmc --help` and TUI |
| Alias dispatch | `/s <q>` where `s` is alias of `shell` | handler invoked with `["<q>"]` |
| `/help` rendering | N/A | output equals `registry.help_lines("repl")` joined by newlines |
| Single-edit rename | rename `delegate` → `sub` in one place | REPL, CLI, `/help`, completion all switch together |
| Duplicate alias | two `CommandDef`s share an alias | import raises `DuplicateCommandError` |
| Unknown command | `/nope` | surface reports `Unknown command: /nope`, no crash |

#### Integration scenarios

| Scenario | Steps | Expected result |
|----------|-------|-----------------|
| TUI adoption | TUI reads `registry.by_scope("tui")` and `registry.completer("tui")` | no command is declared in the TUI module itself |
| New command added to REPL | one edit to `src/llmc/commands.py` | REPL autocompletion + `/help` update automatically, no other file touched |
| Command gated to CLI only | `scopes={"cli"}` | REPL dispatcher reports unknown command; CLI exposes it |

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

- 2026-04-18: SP_LLMC_06_02 updated — `web_search_tavily.max_results` default lowered from 5 → 1 to protect small-context models (8K-32K per [C_LLMC_01_06]). Schema description now instructs the LLM to refine the query rather than raise the result count. Captured as must-level rule [R_ARCH_07] in `.dev_flow/rules/architecture.md`.
- 2026-04-18: SP_LLMC_06_01 extended with full registry-entry contract and migration-facing invariants. Added SP_LLMC_06_06 (tool registration decorator) and SP_LLMC_06_07 (tool auto-discovery) implementing [C_LLMC_02_07]. Rewrote SP_LLMC_09_01 and SP_LLMC_09_02 to derive surfaces from a registry; added SP_LLMC_09_03 (command registry — CommandDef, registration, lookup, errors, verification) implementing [C_LLMC_02_08]. Plan: [registries.plan.md](./registries.plan.md).
- 2026-04-13: SP_LLMC_05_03 updated — LiteLLMRuntimeProvider dedupes identical tool calls within one `complete()` invocation to avoid redundant web/shell/disk requests.
- 2026-04-13: SP_LLMC_07_01 updated — auto-resume restricted to sessions from the current UTC date; stale-date files start a fresh session.
- 2026-04-13: Removed ContextConfig and per-layer percentage budgets. SP_LLMC_01_04 and SP_LLMC_03_01 updated accordingly.
- 2026-04-08: Removed MockProvider; litellm is now required. Updated MessageMeta to use ContentScores with mandatory `value` field and optional detailed scores. Updated scoring formula and context promotion thresholds.
- 2026-03-30: Added SP_LLMC_11 — provider authentication, interactive `/model`, credential persistence, auth error recovery.
- 2026-03-24: Created reverse-engineered runtime specification during `dev-flow onboard`.