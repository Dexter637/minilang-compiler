from dataclasses import dataclass
from enum import Enum, auto
from .source import Span


class TokenKind(Enum):
    EOF = auto()
    IDENT = auto()
    INT_LITERAL = auto()
    STRING_LITERAL = auto()
    INT = auto(); BOOL = auto(); STRING = auto(); VOID = auto()
    TRUE = auto(); FALSE = auto(); IF = auto(); ELSE = auto(); WHILE = auto(); RETURN = auto()
    LPAREN = auto(); RPAREN = auto(); LBRACE = auto(); RBRACE = auto()
    COMMA = auto(); SEMICOLON = auto()
    ASSIGN = auto(); EQ = auto(); NE = auto(); LT = auto(); LE = auto(); GT = auto(); GE = auto()
    PLUS = auto(); MINUS = auto(); STAR = auto(); SLASH = auto(); PERCENT = auto()
    BANG = auto(); AND_AND = auto(); OR_OR = auto()


@dataclass(frozen=True, slots=True)
class Token:
    kind: TokenKind
    lexeme: str
    value: object | None
    span: Span
