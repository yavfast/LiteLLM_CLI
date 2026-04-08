# Naming Conventions

## [R_NAMING_01] Module names
Severity: **must**

All modules use `snake_case`. Single-word names preferred for utility/leaf modules.

Examples:
- `utils.py`, `models.py`, `config.py`, `parser.py` — correct
- Do NOT use: `Utils.py`, `dataModels.py`

## [R_NAMING_02] Class names
Severity: **must**

PascalCase for all classes.

Examples from `src/llmc/models.py`:
```python
class MessageMeta: ...
class ContextAssembly: ...
class SessionHandle: ...
```

## [R_NAMING_03] Dataclass fields
Severity: **must**

All dataclass fields use `snake_case`.

Example from `src/llmc/models.py`:
```python
@dataclass(slots=True)
class MessageMeta:
    tags: list[str]
    summary: str
    importance: float
    tag_scores: dict[str, float]
```

## [R_NAMING_04] Private methods
Severity: **should**

Internal/implementation methods prefixed with `_`. Public interface methods have no prefix.

Example from `src/llmc/app.py`:
```python
def run_once(self, raw_input: str, json_mode: bool = False) -> dict[str, object]: ...  # public
def _handle(self, raw_input: str, render_output: bool = True) -> ...: ...              # private
def _expand_file_refs(self, text: str, file_refs: list[str]) -> str: ...               # private
```

## [R_NAMING_05] Constants
Severity: **should**

Module-level constants use `SCREAMING_SNAKE_CASE`.

Example from `src/llmc/parser.py`:
```python
FILE_REF_PATTERN = re.compile(r"(?<!\S)@([^\s]+)")
HASHTAG_PATTERN = re.compile(r"#[a-zA-Z0-9_\-/]+")
EXTENSION_TAGS = { ... }
KEYWORD_TAGS = { ... }
```
