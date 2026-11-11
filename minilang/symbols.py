from dataclasses import dataclass
from .source import Span
from .typesys import Type


@dataclass(frozen=True, slots=True)
class Symbol:
    id: int
    name: str
    type: Type
    kind: str
    slot: int
    span: Span


@dataclass(frozen=True, slots=True)
class FunctionSymbol:
    name: str
    param_types: tuple[Type, ...]
    return_type: Type
    function_index: int
    span: Span
