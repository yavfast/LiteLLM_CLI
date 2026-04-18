# Architectural Rules

## [R_ARCH_01] Dependency direction is strictly bottom-up
Severity: **must**

Higher-layer modules may import from lower layers. Lower-layer modules MUST NOT import from higher layers.
The dependency order is:

```
utils / config (Layer 0)
    ↓
models (Layer 1)
    ↓
parser, storage, console, roles (Layer 2)
    ↓
context, tools, providers (Layer 3)
    ↓
subagents (Layer 4)
    ↓
app (Layer 5)
    ↓
cli (Layer 6)
```

Violation example (FORBIDDEN): `models.py` importing from `context.py`.

## [R_ARCH_02] Single source of domain types
Severity: **must**

All shared domain dataclasses live in `models.py`. No other module may define
application-domain data structures. Helper-local dataclasses for provider internals
are exempt.

## [R_ARCH_03] Optional dependencies wrapped at import site
Severity: **must**

Optional third-party packages (`rich`, `litellm`, `yaml`) are wrapped with `try/except ImportError`
at module-top or inside function bodies. The application must remain functional without them.

Example from `src/llmc/console.py`:
```python
try:
    from rich.console import Console
    from rich.markdown import Markdown
except ImportError:
    Console = None
    Markdown = None
```

Example from `src/llmc/providers.py`:
```python
def complete(self, ...):
    from litellm import completion  # deferred — only when actually needed
```

## [R_ARCH_04] Subagents run in isolated processes
Severity: **must**

Subagent delegation spawns a new `llmc run` process. In-process subagent graphs
(e.g. threading, asyncio task dispatch to same LLM client) are NOT used.
This ensures session and context isolation.

Reference: `src/llmc/subagents.py`

## [R_ARCH_05] Configuration is loaded once and injected
Severity: **should**

`AppConfig` is loaded once in `LLMCApplication.__init__` and injected into all subsystems.
Subsystems do not call `load_config()` independently.

## [R_ARCH_06] No global mutable state
Severity: **must**

No module-level mutable state. All state lives inside class instances.
Module-level constants (regex patterns, tag maps) are immutable.

## [R_ARCH_07] Bulk-data tool defaults minimize context consumption
Severity: **must**

Tools that can return variable-sized payloads (web search, file listings,
system status with selectable scopes, shell output, any future bulk fetcher)
default to the **smallest useful payload**. Callers — typically the LLM —
must explicitly opt into more.

Rationale: [C_LLMC_01_06] targets 8K-32K context windows. A tool that defaults
to 5-10 results gives the model no budget to reason; it forces context bloat
on every unrelated turn that follows. A tool that defaults to 1 result lets
the model refine the query and call again if the single result is insufficient
— a cheaper, higher-quality pattern than bulk fetching and filtering in-context.

Rules for authors of such tools:
- Set the default to the minimum useful count (typically `1`).
- In the schema description, explicitly tell the model to refine the query
  instead of raising the count. The schema is the model's instruction surface
  — silence here is an instruction to guess.
- Document the default and the reasoning in the tool's spec section.

Example — [src/llmc/tools/web_search_tavily.py](../../src/llmc/tools/web_search_tavily.py):
```python
"max_results": {
    "type": "integer",
    "description": (
        "Number of results to return. Default 1. Raise only when "
        "you explicitly need to compare multiple sources..."
    ),
    "default": 1,
},
```

Anti-pattern:
```python
# The model sees "default: 10" and fetches 10 results on every call,
# regardless of whether the question actually needs them.
"max_results": {"type": "integer", "default": 10}
```
