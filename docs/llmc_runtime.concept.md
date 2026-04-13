# llmc Runtime Concept

Status: active
Concept-ID: C_LLMC_01_01
Version: v1
Last-Updated: 2026-03-24
Depends on: [AI_DSL_concept.md](./AI_DSL_concept.md)
Supersedes: informal runtime notes in [project_concept.md](./project_concept.md) and [implementation_plan.md](./implementation_plan.md)

## 1. Intent

`llmc` is a terminal-first LLM client that treats conversation state as a dynamically assembled context, not a flat transcript. The runtime optimizes each request by combining persistent project knowledge, scored historical messages, and a small raw sliding window before delegating to a model provider.

The current implementation is a pragmatic Python baseline focused on local execution, JSONL persistence, structured LLM responses, and minimal but usable agent delegation.

## 2. Scope

This concept covers the implemented runtime in [src/llmc](./../src/llmc).

Included:
- CLI and REPL execution flow
- context assembly and message scoring
- JSONL session persistence
- provider abstraction with LiteLLM
- built-in tool execution for web search and system status
- role-based subagent delegation via separate process execution

Explicitly out of scope for the current runtime baseline:
- streaming token rendering
- vector or embedding-based semantic retrieval
- parallel multi-subagent orchestration
- structured parsing of AI-DSL into a runtime schema
- full-screen TUI frameworks

## 3. Architecture Drivers

### [C_LLMC_01_01] Predictable context budgets

Every model call must fit inside a bounded token budget. The prompt material is split into four named layers; each layer provides its full content without a fixed percentage allocation.

### [C_LLMC_01_02] Cheap persistence

Conversation state must survive process restarts without a database dependency. JSONL files and markdown snapshots are the primary persistence strategy.

### [C_LLMC_01_03] Graceful degradation

The application must continue working when model capabilities vary. This is why the implementation keeps heuristic tag inference, fallback metadata synthesis, and non-streaming fallback behavior. The `litellm` package is required for provider connectivity.

### [C_LLMC_01_04] Tool usage without orchestration bloat

Built-in tools should be available both through provider tool-calling and through simple preflight execution for obviously current-data requests.

### [C_LLMC_01_05] Lightweight delegation

Subagents are isolated by spawning a second `llmc run` process with another role, instead of running a more complex in-process agent graph.

## 4. Runtime Model

### [C_LLMC_02_01] Four-layer context assembly

Before every non-command prompt, the runtime assembles four context layers:
- `system_core`
- `project_state`
- `topic_context`
- `active_window`

Each layer provides its full content. Layers have natural size bounds: `topic_context` is limited to the top 8 scored messages, `active_window` to the last 6 messages. The total token usage is reported per layer but not constrained by fixed allocations.

### [C_LLMC_02_02] Structured response contract

The provider is instructed to return JSON with:
- `user_meta`
- `assistant_meta`
- `response`

The runtime uses these metadata objects to persist summaries, tags, content scores (with mandatory `value` and optional detailed evaluation), and per-tag scores. When the provider returns invalid JSON, the runtime synthesizes fallback metadata locally.

### [C_LLMC_02_03] Persistence loop

Each interaction writes two JSONL records, one for the user message and one for the assistant message. High-importance assistant messages are additionally promoted into project and topic markdown context files.

### [C_LLMC_02_04] Tool integration modes

Tool execution exists in two modes:
- preflight tool injection based on obvious user keywords
- provider-driven tool calls via LiteLLM's function-calling loop

This dual mode reduces model dependence for obvious live-data requests while preserving general tool-calling for capable providers.

### [C_LLMC_02_06] META_DATA block

The prompt includes a `META_DATA` section placed immediately before `USER_MESSAGE`. It always contains `current_datetime` (local time with timezone and weekday) so the model can correctly interpret relative time references ("tomorrow", "last week"). The block is extensible for additional runtime metadata.

### [C_LLMC_02_05] Role resolution

Roles are stored as markdown files and selected through tag-based heuristics. The current implementation uses file-based role prompts rather than parsing the AI-DSL specification into structured runtime objects.

## 5. Components

### [C_LLMC_03_01] Entry and orchestration

- [src/llmc/cli.py](./../src/llmc/cli.py)
- [src/llmc/app.py](./../src/llmc/app.py)

The CLI parses modes and flags. `LLMCApplication` is the runtime orchestrator that binds parsing, context assembly, provider execution, storage, and terminal rendering.

### [C_LLMC_03_02] Domain and persistence

- [src/llmc/models.py](./../src/llmc/models.py)
- [src/llmc/storage.py](./../src/llmc/storage.py)

The domain model centers on message records, metadata, assembled context layers, and session handles. Storage is append-only JSONL with compaction support.

### [C_LLMC_03_03] Context engine

- [src/llmc/context.py](./../src/llmc/context.py)
- [contexts/projects/default](./../contexts/projects/default)
- [contexts/topics](./../contexts/topics)

The context engine scores messages by freshness, tag relevance, and importance, then merges persistent markdown context with recent session history.

### [C_LLMC_03_04] Provider and tool boundary

- [src/llmc/providers.py](./../src/llmc/providers.py)
- [src/llmc/tools.py](./../src/llmc/tools.py)

Providers transform a composed prompt into a structured response. Tools expose schema and execution logic for the provider loop and explicit commands.

### [C_LLMC_03_05] Roles and delegation

- [src/llmc/roles.py](./../src/llmc/roles.py)
- [src/llmc/subagents.py](./../src/llmc/subagents.py)
- [roles](./../roles)

Role selection is simple, deterministic, and file-backed. Delegation is process-isolated and currently serial.

## 6. Integration Points

### [C_LLMC_04_01] Local configuration

The runtime reads optional user config from `~/.config/llmc/config.yaml` and merges it over dataclass defaults.

### [C_LLMC_04_02] Local model backends

The default configuration expects an Ollama-compatible endpoint for local models, but the actual inference boundary is abstracted through LiteLLM.

### [C_LLMC_04_03] External web search

Tavily integration is optional and activated only when `TAVILY_API_KEY` is present.

### [C_LLMC_04_04] Repository-local memory

The runtime treats `sessions/`, `contexts/`, and `roles/` as part of its operational filesystem contract.

## 7. Constraints and Non-Goals

### [C_LLMC_05_01] Markdown roles are the runtime source of truth

Although AI-DSL documents exist in `docs/`, the runtime does not parse them into executable role schemas. The `.ai.md` files are authoritative for behavior.

### [C_LLMC_05_02] Tag inference is heuristic

Tagging depends on hashtags, keywords, and file extensions. There is no ontology, classifier, or embedding layer.

### [C_LLMC_05_03] Compaction favors continuity over perfect recall

Older messages are reduced to summaries rather than preserved in full. This is intentional to keep storage simple and prompt size bounded.

## 8. Success Criteria for the Onboarded Baseline

The current runtime concept is satisfied when:
- a prompt can be executed through `llmc run` or the REPL
- session history survives in JSONL
- context is assembled from runtime state and markdown memory
- model output is normalized into `MessageMeta`
- built-in tools can be invoked directly or via provider tool calls
- delegation produces a role-selected child run

## 9. Changelog

- 2026-04-08: Removed mock provider; litellm is required. Updated metadata model to ContentScores with value + optional detailed fields.
- 2026-04-13: Removed fixed percentage budget allocation from four-layer context assembly. Layers now provide full content without configurable `_pct` splits.
- 2026-03-24: Created authoritative runtime concept from the implemented codebase during `dev-flow onboard`.