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

### [C_LLMC_01_06] Small-context LLM compatibility

The runtime deliberately targets models with modest context windows (8K–32K tokens). Every design decision around prompt assembly is subordinate to this constraint: the final prompt must remain compact enough that small local or cheap cloud models can serve it without truncation. This is why [C_LLMC_01_01] treats each layer's content as negotiable and why the context engine prefers recomposition over accumulation — the goal is not to give the model everything we know, but to give it the smallest correct slice.

### [C_LLMC_01_07] Continuous session with dynamic topic-centered context

The runtime explores a specific idea: a session is conceptually continuous, but the context that reaches the model is reassembled on every turn around the **currently active topic**. When the user's attention shifts, older messages that no longer score as relevant drop out of `topic_context` and are replaced by fresher, topically-related material from storage. Scoring (freshness + tag relevance + importance) is the mechanism; the layered assembly is the shape. This is why prompt material is not append-only and why the runtime does not attempt to preserve a stable prefix between turns — stability would work against the core hypothesis that topic-drifted context outperforms chronological context on small models.

### [C_LLMC_01_08] Prompt caching is desirable but not a priority

Prompt caching (Anthropic / OpenAI cached prefix, LiteLLM-level caching) is welcome when it happens to work, but the runtime does not treat cache stability as a design constraint. Reassembling the prompt every turn (driven by [C_LLMC_01_06] and [C_LLMC_01_07]) by definition defeats most prefix-cache schemes, and that trade-off is accepted. If a future evolution can preserve caching *without* compromising compactness or topic-adaptivity, it is welcome; but neither of those two properties is up for negotiation in exchange for cache hits.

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

Tool execution exists in two modes, both drawing from the central tool registry ([C_LLMC_02_07]):
- preflight tool injection based on obvious user keywords
- provider-driven tool calls via LiteLLM's function-calling loop

This dual mode reduces model dependence for obvious live-data requests while preserving general tool-calling for capable providers. The registry is the single authority on which tools exist, what schemas they expose, and how they execute — neither mode maintains its own list.

### [C_LLMC_02_06] META_DATA block

The prompt includes a `META_DATA` section placed immediately before `USER_MESSAGE`. It always contains `current_datetime` (local time with timezone and weekday) so the model can correctly interpret relative time references ("tomorrow", "last week"). The block is extensible for additional runtime metadata.

### [C_LLMC_02_05] Role resolution

Roles are stored as markdown files and selected through tag-based heuristics. The current implementation uses file-based role prompts rather than parsing the AI-DSL specification into structured runtime objects.

### [C_LLMC_02_07] Tool registry with auto-registration

Tools are declared once, in one place, and surfaced everywhere from a single
registry. Each tool is a self-contained unit — one module under the tools
package — that attaches itself to the registry at import time via a
registration decorator. The registry discovers tool modules by walking the
package; nothing in the rest of the runtime hard-codes the list.

The registry is the sole source of tool knowledge for both integration modes
([C_LLMC_02_04]): preflight injection looks tools up by name; the provider
loop serializes the registry's schemas into the `AVAILABLE_TOOLS` block of
the prompt ([SP_LLMC_04_02]). Tests and built-in commands (`/web`, `/status`)
use the same registry — no parallel wiring.

Motivation:
- Adding a tool must be a **one-file** change. The cost of "one new tool" in
  the current shape is edits across `tools.py`, wiring in `app.py`, and
  keeping `AVAILABLE_TOOLS` aligned. This friction has no conceptual
  justification.
- Schema authorship stays local to the tool. Auto-generation from typed
  signatures is welcome as an ergonomic win but not mandated — the registry
  treats each schema as opaque JSON coming from its owning module.
- Third-party / experimental tools become trivial to plug in without
  touching core runtime files.

Scope: the registry formalizes *declaration and discovery*. It does not
change tool semantics, the preflight heuristic, or the provider loop — those
remain as defined in [C_LLMC_02_04] and [SP_LLMC_05_03]. It does not
introduce per-tool approval, sandboxing, or capability scopes — those would
be separate concepts layered on top.

Inspiration: hermes-agent's `tools/registry.py` + decorator-based
registration pattern (see [ext_adoption/hermes-agent.md §1](./ext_adoption/hermes-agent.md)).
Adapted — not copied — because llmc does not share hermes' frozen-prefix
caching policy ([C_LLMC_01_08]), and the registry must coexist naturally
with the dynamic context reassembly of [C_LLMC_01_07].

### [C_LLMC_02_08] Command registry as single source of truth

Slash commands (REPL today, TUI shortly) and top-level CLI subcommands are
declared once in a central command registry. Each entry carries name,
aliases, handler reference, help text, and completion hints. All user-facing
surfaces — CLI dispatcher, REPL dispatcher, TUI dispatcher, `/help` output,
auto-completion — consume the same entries; none declares its own.

Motivation:
- The REPL (`_handle_command` in `app.py`) and the CLI argument parser
  already encode the same commands in two different shapes, and `/help`
  text ([src/llmc/console.py](./../src/llmc/console.py)) maintains a third
  hand-written copy. The upcoming TUI ([src/llmc/tui.py](./../src/llmc/tui.py))
  would become a fourth. A command rename or new alias today needs edits
  in every surface — trivially error-prone as surfaces multiply.
- `/help`, auto-completion, and dispatcher behavior must never drift out of
  sync with the actual handler set. A single declarative list makes drift
  architecturally impossible rather than merely discouraged.
- Unifying before TUI lands is the cheap moment — afterward the duplication
  hardens across three code paths.

Scope: commands remain a thin surface over existing runtime methods. The
registry formalizes *how they are declared*, not *what they do*. Handler
implementations, permission checks, and argument parsing live in their
existing modules; the registry only names and indexes them.

Non-goals:
- The registry does not replace `shlex`-based argument parsing
  ([SP_LLMC_02_01]).
- It does not introduce a plugin loader for external commands at this
  stage — it is a refactor of existing commands into a uniform surface.
- It does not change the `/` prefix convention or command semantics.

Inspiration: hermes-agent's `COMMAND_REGISTRY` pattern (see
[ext_adoption/hermes-agent.md §2](./ext_adoption/hermes-agent.md)). The idea
transfers cleanly because it is a structural refactor with no dependency on
hermes' unrelated design choices.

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
- [src/llmc/tools.py](./../src/llmc/tools.py) — current single-module layout; target is a `src/llmc/tools/` package per [C_LLMC_02_07]
- planned: `src/llmc/commands.py` — central command registry per [C_LLMC_02_08]

Providers transform a composed prompt into a structured response. Tools expose schema and execution logic for the provider loop and explicit commands. Tool and command inventories live in their respective registries ([C_LLMC_02_07], [C_LLMC_02_08]) rather than in hand-maintained dispatcher branches.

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

- 2026-04-18: Added [C_LLMC_02_07] Tool registry with auto-registration and [C_LLMC_02_08] Command registry as single source of truth. Updated [C_LLMC_02_04] to reference the tool registry; extended [C_LLMC_03_04] with forward pointer to the `tools/` package and the planned `commands.py`. Inspiration — see [ext_adoption/hermes-agent.md](./ext_adoption/hermes-agent.md) §1, §2. No code changes in this revision; contracts land in the subsequent `spec` phase.
- 2026-04-18: Added drivers [C_LLMC_01_06] small-context LLM compatibility, [C_LLMC_01_07] continuous session with dynamic topic-centered context, [C_LLMC_01_08] prompt caching explicitly deprioritized. Records a design intent that was previously implicit: compactness and topic-adaptivity take precedence over cache stability.
- 2026-04-08: Removed mock provider; litellm is required. Updated metadata model to ContentScores with value + optional detailed fields.
- 2026-04-13: Removed fixed percentage budget allocation from four-layer context assembly. Layers now provide full content without configurable `_pct` splits.
- 2026-03-24: Created authoritative runtime concept from the implemented codebase during `dev-flow onboard`.