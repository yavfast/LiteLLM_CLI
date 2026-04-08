# Dependency Graph

Generated: 2026-03-29

## Import Map

Each entry lists which project modules it imports from.

| Module | Imports from (project) |
|--------|------------------------|
| `utils` | *(none — leaf)* |
| `models` | `utils` |
| `config` | *(none — leaf)* |
| `parser` | `models`, `utils` |
| `storage` | `models`, `utils` |
| `console` | `models` |
| `roles` | `models` |
| `context` | `config`, `models`, `utils` |
| `tools` | `models`, `utils` |
| `providers` | `config`, `models`, `parser` |
| `subagents` | `roles` |
| `app` | `config`, `console`, `context`, `models`, `parser`, `providers`, `storage`, `subagents`, `tools`, `utils` |
| `cli` | `app`, `providers` |

## Directed Graph (A → B means A depends on B)

```
cli         → app → config, console, context, models, parser, providers, storage, subagents, tools, utils
app         → config, console, context, models, parser, providers, storage, subagents, tools, utils
subagents   → roles → models
providers   → config, models, parser
context     → config, models, utils
tools       → models, utils
console     → models
storage     → models, utils
parser      → models, utils
roles       → models
models      → utils
config      (leaf)
utils       (leaf)
```

## Circular Dependencies

None detected.
