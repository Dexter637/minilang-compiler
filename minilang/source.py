from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Span:
    start_offset: int
    end_offset: int
    start_line: int
    start_column: int
    end_line: int
    end_column: int


@dataclass(frozen=True, slots=True)
class SourceMap:
    filename: str
    source: str
