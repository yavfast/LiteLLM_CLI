from pathlib import Path


_SRC_PACKAGE = Path(__file__).resolve().parent.parent / "src" / "llmc"

__path__ = [str(_SRC_PACKAGE)]

_init_globals = globals()
_init_globals["__file__"] = str(_SRC_PACKAGE / "__init__.py")
_init_globals["__package__"] = "llmc"
exec((_SRC_PACKAGE / "__init__.py").read_text(encoding="utf-8"), _init_globals)