"""Immutable syntax tree nodes for MiniLang."""
from dataclasses import dataclass
from .source import Span


@dataclass(frozen=True, slots=True)
class Node: span: Span
@dataclass(frozen=True, slots=True)
class Program(Node): functions: tuple["FunctionDecl", ...]
@dataclass(frozen=True, slots=True)
class Param(Node): name: str; type_name: str
@dataclass(frozen=True, slots=True)
class FunctionDecl(Node): name: str; return_type: str; params: tuple[Param, ...]; body: "Block"
@dataclass(frozen=True, slots=True)
class Block(Node): statements: tuple["Stmt", ...]
@dataclass(frozen=True, slots=True)
class VarDecl(Node): name: str; type_name: str; initializer: "Expr | None"
@dataclass(frozen=True, slots=True)
class ExprStmt(Node): expr: "Expr"
@dataclass(frozen=True, slots=True)
class IfStmt(Node): condition: "Expr"; then_branch: "Stmt"; else_branch: "Stmt | None"
@dataclass(frozen=True, slots=True)
class WhileStmt(Node): condition: "Expr"; body: "Stmt"
@dataclass(frozen=True, slots=True)
class ReturnStmt(Node): value: "Expr | None"
@dataclass(frozen=True, slots=True)
class EmptyStmt(Node): pass
@dataclass(frozen=True, slots=True)
class IntLiteral(Node): value: int; parenthesized: bool = False
@dataclass(frozen=True, slots=True)
class BoolLiteral(Node): value: bool
@dataclass(frozen=True, slots=True)
class StringLiteral(Node): value: str
@dataclass(frozen=True, slots=True)
class NameExpr(Node): name: str
@dataclass(frozen=True, slots=True)
class UnaryExpr(Node): op: str; operand: "Expr"
@dataclass(frozen=True, slots=True)
class BinaryExpr(Node): op: str; left: "Expr"; right: "Expr"
@dataclass(frozen=True, slots=True)
class AssignExpr(Node): name: str; value: "Expr"
@dataclass(frozen=True, slots=True)
class CallExpr(Node): callee_name: str; args: tuple["Expr", ...]

Stmt = Block | VarDecl | ExprStmt | IfStmt | WhileStmt | ReturnStmt | EmptyStmt
Expr = IntLiteral | BoolLiteral | StringLiteral | NameExpr | UnaryExpr | BinaryExpr | AssignExpr | CallExpr
