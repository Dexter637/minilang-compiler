from enum import Enum


class Type(str, Enum):
    INT = "int"
    BOOL = "bool"
    STRING = "string"
    VOID = "void"


def parse_type(name: str) -> Type: return Type(name)
