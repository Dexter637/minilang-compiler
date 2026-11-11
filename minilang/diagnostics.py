from dataclasses import dataclass
from .source import Span


@dataclass(frozen=True, slots=True)
class Diagnostic:
    severity: str
    code: str
    message: str
    span: Span | None = None
    notes: tuple[str, ...] = ()
    filename: str | None = None

    def __str__(self) -> str:
        if self.span is None:
            prefix=f"{self.filename}: " if self.filename else ""
            return f"{prefix}{self.severity}: {self.code}: {self.message}"
        location=f"{self.span.start_line}:{self.span.start_column}"
        if self.filename: location=f"{self.filename}:{location}"
        return (f"{location}: {self.severity}: "
                f"{self.code}: {self.message}")
