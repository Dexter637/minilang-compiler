"""Typed three-address IR records."""
from dataclasses import dataclass
from .source import Span
from .typesys import Type


@dataclass(frozen=True, slots=True)
class Instruction:
    op: str
    dest: int | None = None
    args: tuple[object, ...] = ()
    type: Type | None = None
    span: Span | None = None


@dataclass(frozen=True, slots=True)
class Terminator:
    op: str
    args: tuple[object, ...] = ()
    span: Span | None = None


@dataclass(frozen=True, slots=True)
class BasicBlock:
    id: int
    instructions: tuple[Instruction, ...]
    terminator: Terminator
    predecessors: tuple[int, ...] = ()
    successors: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class FunctionIR:
    function_index: int
    name: str
    return_type: Type
    param_types: tuple[Type, ...]
    slot_types: tuple[Type, ...]
    blocks: tuple[BasicBlock, ...]
    entry: int
    exit: int
    register_types: tuple[Type, ...]


@dataclass(frozen=True, slots=True)
class ModuleIR:
    functions: tuple[FunctionIR, ...]
    typed_program: object | None = None
