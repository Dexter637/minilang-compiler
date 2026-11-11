from dataclasses import dataclass
from .diagnostics import Diagnostic
from .source import Span
from .tokens import Token, TokenKind as K


@dataclass(frozen=True, slots=True)
class LexResult:
    tokens: tuple[Token, ...]
    diagnostics: tuple[Diagnostic, ...]


KEYWORDS = {"int": K.INT, "bool": K.BOOL, "string": K.STRING, "void": K.VOID,
            "true": K.TRUE, "false": K.FALSE, "if": K.IF, "else": K.ELSE,
            "while": K.WHILE, "return": K.RETURN}
PUNCT = {"(": K.LPAREN, ")": K.RPAREN, "{": K.LBRACE, "}": K.RBRACE,
         ",": K.COMMA, ";": K.SEMICOLON, "+": K.PLUS, "-": K.MINUS,
         "*": K.STAR, "/": K.SLASH, "%": K.PERCENT}
OPS = {"=": K.ASSIGN, "==": K.EQ, "!": K.BANG, "!=": K.NE,
       "<": K.LT, "<=": K.LE, ">": K.GT, ">=": K.GE,
       "&&": K.AND_AND, "||": K.OR_OR}
I64_LITERAL_MAX = 1 << 63


def lex(source: str, filename: str = "<memory>") -> LexResult:
    out: list[Token] = []; errors: list[Diagnostic] = []
    i = 0; line = 1; col = 1; n = len(source)
    def advance() -> str:
        nonlocal i, line, col
        c = source[i]; i += 1
        if c == "\n": line += 1; col = 1
        else: col += 1
        return c
    def span(a: int, l: int, c: int) -> Span: return Span(a, i, l, c, line, col)
    def emit(kind: K, a: int, l: int, c: int, value=None): out.append(Token(kind, source[a:i], value, span(a,l,c)))
    while i < n:
        ch = source[i]
        if ch.isspace(): advance(); continue
        a, l, c = i, line, col
        if source.startswith("//", i):
            while i < n and source[i] != "\n": advance()
            continue
        if source.startswith("/*", i):
            advance(); advance()
            while i < n and not source.startswith("*/", i): advance()
            if i == n: errors.append(Diagnostic("error", "E_UNTERMINATED_COMMENT", "unterminated block comment", Span(a,i,l,c,line,col),filename=filename))
            else: advance(); advance()
            continue
        if ch.isascii() and (ch.isalpha() or ch == "_"):
            advance()
            while i < n and source[i].isascii() and (source[i].isalnum() or source[i] == "_"): advance()
            text = source[a:i]; emit(KEYWORDS.get(text, K.IDENT), a,l,c,text if text not in KEYWORDS else None); continue
        if ch.isdigit() and ch.isascii():
            advance()
            while i < n and source[i].isdigit() and source[i].isascii(): advance()
            digits=source[a:i].lstrip("0") or "0"
            limit=str(I64_LITERAL_MAX)
            if len(digits)>len(limit) or (len(digits)==len(limit) and digits>limit):
                value=0
                errors.append(Diagnostic("error", "E_INT_RANGE", "integer literal exceeds signed 64-bit range", span(a,l,c),filename=filename))
            else: value=int(digits)
            emit(K.INT_LITERAL,a,l,c,value); continue
        if ch == '"':
            advance(); chars=[]; valid=True; scalar_valid=True; closed=False
            escapes={"\\":"\\", '"':'"', "n":"\n", "r":"\r", "t":"\t"}
            while i < n:
                if source[i] == '"': advance(); closed=True; break
                if source[i] == "\n": break
                if source[i] == "\\":
                    advance()
                    if i >= n: break
                    e=advance()
                    if e not in escapes: valid=False
                    else: chars.append(escapes[e])
                else:
                    value=advance()
                    if 0xd800<=ord(value)<=0xdfff: scalar_valid=False
                    else: chars.append(value)
            if not closed: errors.append(Diagnostic("error", "E_UNTERMINATED_STRING", "unterminated string literal", span(a,l,c),filename=filename))
            elif not valid: errors.append(Diagnostic("error", "E_INVALID_ESCAPE", "invalid string escape", span(a,l,c),filename=filename))
            elif not scalar_valid: errors.append(Diagnostic("error", "E_INVALID_STRING", "string contains a non-scalar Unicode code point", span(a,l,c),filename=filename))
            else: emit(K.STRING_LITERAL,a,l,c,"".join(chars))
            continue
        two = source[i:i+2]
        if two in OPS and len(two)==2: advance(); advance(); emit(OPS[two],a,l,c); continue
        if ch in OPS: advance(); emit(OPS[ch],a,l,c); continue
        if ch in PUNCT: advance(); emit(PUNCT[ch],a,l,c); continue
        advance(); errors.append(Diagnostic("error", "E_INVALID_CHAR", f"invalid character {ch!r}", span(a,l,c),filename=filename))
    eof = Span(i,i,line,col,line,col); out.append(Token(K.EOF,"",None,eof))
    return LexResult(tuple(out), tuple(errors))
