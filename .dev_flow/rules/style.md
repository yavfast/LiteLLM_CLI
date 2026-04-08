# Code Style

## [R_STYLE_01] Future annotations import
Severity: **must**

All modules start with `from __future__ import annotations`.

## [R_STYLE_02] Full type annotations on public signatures
Severity: **should**

All public functions and methods have parameter and return type annotations.
Private (`_`-prefixed) methods should also be annotated.

Example from `src/llmc/utils.py`:
```python
def token_count(text: str) -> int: ...
def slugify(value: str) -> str: ...
def ensure_dir(path: Path) -> Path: ...
def dedupe_preserve_order(items: Iterable[T]) -> list[T]: ...
```

## [R_STYLE_03] `dict[str, Any]` over `Dict[str, Any]`
Severity: **should**

Use lowercase built-in generics (`dict`, `list`, `tuple`) instead of `typing.Dict`, `typing.List`, etc.
(Enabled by `from __future__ import annotations`.)

## [R_STYLE_04] Union types with `X | Y` syntax
Severity: **should**

Use `str | None` instead of `Optional[str]`.

Example from `src/llmc/app.py`:
```python
def __init__(self, root_dir: Path, config_path: Path | None = None, provider_override: str | None = None) -> None:
```

## [R_STYLE_05] `encode_ascii=False` in all json.dumps calls
Severity: **must**

All `json.dumps()` calls include `ensure_ascii=False` to properly handle Unicode content.

Example from `src/llmc/storage.py`:
```python
fh.write(json.dumps(message.to_record(), ensure_ascii=False) + "\n")
```

## [R_STYLE_06] `encoding="utf-8"` in all file operations
Severity: **must**

All `open()` / `Path.read_text()` / `Path.write_text()` calls explicitly specify `encoding="utf-8"`.

Example from `src/llmc/roles.py`:
```python
content=path.read_text(encoding="utf-8")
```
