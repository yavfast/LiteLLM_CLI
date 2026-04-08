# Project Structure

Scanned: 2026-03-29
Root: /home/yavfast/Projects/LiteLLM_CLI

## Source Tree (annotated)

```
LiteLLM_CLI/
├── pyproject.toml              # Build config, dependencies, entry points
├── llmc.sh                     # Shell wrapper (legacy / dev convenience)
├── sitecustomize.py            # Python path customization for editable installs
│
├── src/llmc/                   # Main application package
│   ├── __init__.py             # Package version declaration
│   ├── __main__.py             # python -m llmc entrypoint
│   ├── app.py                  # Application orchestrator — LLMCApplication class
│   ├── cli.py                  # argparse CLI entrypoint — main()
│   ├── config.py               # Configuration dataclasses + YAML loader
│   ├── console.py              # TerminalConsole — rich/plain rendering
│   ├── context.py              # ContextManager — dynamic context assembly
│   ├── models.py               # All shared data structures (Message, ContextAssembly, etc.)
│   ├── parser.py               # User input tokenizer and tag inference
│   ├── providers.py            # LLM provider abstraction (LiteLLM, Mock, Ollama)
│   ├── roles.py                # Role registry — .ai.md file loader
│   ├── storage.py              # JSONL session store
│   ├── subagents.py            # Subprocess-based subagent launcher
│   ├── tools.py                # Built-in tools: Tavily web search, system status
│   └── utils.py                # Pure helpers: token counting, time, slugify, etc.
│
├── tests/                      # pytest test suite
│   ├── test_cli.py             # argparse and run-once behavior
│   ├── test_context.py         # Context assembly and scoring
│   ├── test_models.py          # MessageMeta, Message serialization
│   ├── test_parser.py          # Input parsing and tag inference
│   ├── test_provider_tools.py  # LiteLLM provider tool-calling loop
│   ├── test_storage.py         # SessionStore CRUD + compaction
│   ├── test_thinking.py        # Thinking/reasoning effort override behavior
│   ├── test_tools.py           # TavilyWebSearchTool, SystemStatusTool
│   ├── test_builtin_tool_usage.py  # Mock provider tool execution integration
│   └── live_integration_flows.py   # Non-pytest manual/live flow scripts
│
├── contexts/                   # Runtime context data (populated by ContextManager)
│   ├── projects/default/       # Default project context
│   │   ├── _state.md           # Auto-updated project state snapshot
│   │   └── architecture.md     # Architecture reference (manually maintained)
│   └── topics/                 # Per-tag topic context files (auto-populated)
│       ├── general.md          # #general tag context
│       ├── assistant.md        # #assistant tag context
│       ├── context.md          # #context tag context
│       └── ...                 # Other topic files
│
├── roles/                      # Agent role definitions (.ai.md)
│   ├── main_agent.ai.md        # Default agent role
│   ├── code_reviewer.ai.md     # Code review role
│   ├── refactorer.ai.md        # Refactoring role
│   ├── researcher.ai.md        # Research role
│   └── _contexts/              # Role-specific context overrides
│       ├── main_agent.context.md
│       ├── code_reviewer.context.md
│       └── researcher.context.md
│
├── sessions/                   # JSONL conversation sessions (auto-created)
│   └── *.jsonl                 # One file per session
│
├── docs/                       # Dev-flow documentation
│   ├── _index.md               # Document catalog
│   ├── llmc_runtime.concept.md # Active runtime concept
│   ├── llmc_runtime.sp.md      # Active runtime specification
│   ├── llmc_runtime.plan.md    # Completed implementation plan
│   └── ...                     # Historical design notes
└── .dev_flow/                  # Dev-flow workflow state
    ├── active_context.md       # Current work item tracking
    ├── onboard/                # Onboard phase artifacts
    ├── rules/                  # Project coding rules
    └── skills/                 # Project knowledge skills
```

## Key Directories

| Directory | Purpose |
|-----------|---------|
| `src/llmc/` | All production source code |
| `tests/` | pytest-based test suite |
| `contexts/` | Persisted context files read by ContextManager at runtime |
| `roles/` | AI role definitions loaded as system prompts |
| `sessions/` | JSONL conversation history (gitignored in practice) |
| `docs/` | Dev-flow pipeline documentation |
| `.dev_flow/` | Workflow infrastructure (rules, skills, active state) |
