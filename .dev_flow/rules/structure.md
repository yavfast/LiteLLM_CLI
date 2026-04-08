# Code Structure

## [R_STRUCT_01] Dataclasses use `slots=True`
Severity: **should**

All dataclass entities use `@dataclass(slots=True)` for memory efficiency and to prevent
accidental attribute creation.

Example from `src/llmc/models.py`:
```python
@dataclass(slots=True)
class Message:
    role: str
    content: str
    meta: MessageMeta = field(default_factory=MessageMeta)
```

## [R_STRUCT_02] Data and logic are separated
Severity: **should**

`models.py` contains only data structures and serialization. Business logic lives in
dedicated modules (`context.py`, `providers.py`, `app.py`).

Do NOT add computation or I/O operations to models — only `to_dict()` / `from_dict()` / computed properties.

## [R_STRUCT_03] `from __future__ import annotations` in all files
Severity: **must**

Every module begins with `from __future__ import annotations` to enable forward references
in type hints without runtime evaluation.

Example in every `src/llmc/*.py` file:
```python
from __future__ import annotations
```

## [R_STRUCT_04] Default values declared with `field()`
Severity: **must**

Mutable defaults (lists, dicts) in dataclasses MUST use `field(default_factory=...)`.
Immutable defaults may use literal syntax.

Example from `src/llmc/models.py`:
```python
@dataclass(slots=True)
class MessageMeta:
    tags: list[str] = field(default_factory=list)
    tag_scores: dict[str, float] = field(default_factory=dict)
    summary: str = ""           # immutable — literal OK
    importance: float = 0.0     # immutable — literal OK
```

## [R_STRUCT_05] Protocol for duck-typed interfaces
Severity: **should**

Use `typing.Protocol` rather than base classes for structural interfaces.

Example from `src/llmc/tools.py`:
```python
class BuiltinTool(Protocol):
    name: str
    def schema(self) -> dict[str, Any]: ...
    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]: ...
```

## [R_STRUCT_06] Class factories use `@classmethod`
Severity: **should**

Named constructors and deserializers use `@classmethod` on the same class.

Example from `src/llmc/models.py`:
```python
@classmethod
def from_dict(cls, data: dict[str, Any] | None) -> "MessageMeta": ...

@classmethod
def from_record(cls, data: dict[str, Any]) -> "Message": ...
```
