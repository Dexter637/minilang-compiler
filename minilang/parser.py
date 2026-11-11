from dataclasses import dataclass
from . import ast_nodes as A
from .diagnostics import Diagnostic
from .source import Span
from .tokens import Token, TokenKind as K


@dataclass(frozen=True, slots=True)
class ParseResult:
    program: A.Program | None
    diagnostics: tuple[Diagnostic, ...]


TYPE_NAMES = {K.INT: "int", K.BOOL: "bool", K.STRING: "string", K.VOID: "void"}
INFIX = {K.OR_OR:(1,"||"), K.AND_AND:(2,"&&"), K.EQ:(3,"=="), K.NE:(3,"!="),
         K.LT:(4,"<"), K.LE:(4,"<="), K.GT:(4,">"), K.GE:(4,">="),
         K.PLUS:(5,"+"), K.MINUS:(5,"-"), K.STAR:(6,"*"), K.SLASH:(6,"/"), K.PERCENT:(6,"%")}


class ParseError(Exception): pass


class Parser:
    def __init__(self, tokens: tuple[Token, ...]):
        if not tokens or tokens[-1].kind is not K.EOF:
            end=tokens[-1].span if tokens else Span(0,0,1,1,1,1)
            eof_span=Span(end.end_offset,end.end_offset,end.end_line,end.end_column,end.end_line,end.end_column)
            tokens=tuple(tokens)+(Token(K.EOF,"",None,eof_span),)
        self.tokens=tokens; self.i=0; self.errors:list[Diagnostic]=[]
    @property
    def current(self): return self.tokens[min(self.i,len(self.tokens)-1)]
    def at(self,*ks): return self.current.kind in ks
    def take(self): t=self.current; self.i+=1; return t
    def match(self,*ks):
        if self.current.kind in ks: return self.take()
        return None
    def expect(self,k,msg=None):
        if self.at(k): return self.take()
        raise ParseError(msg or f"expected {k.name.lower()}")
    @staticmethod
    def join(a:Span,b:Span): return Span(a.start_offset,b.end_offset,a.start_line,a.start_column,b.end_line,b.end_column)
    def error(self,msg): self.errors.append(Diagnostic("error","E_PARSE_EXPECTED",msg,self.current.span))
    def synchronize(self, top=False):
        if self.i < len(self.tokens)-1: self.take()
        while not self.at(K.EOF):
            if self.tokens[self.i-1].kind is K.SEMICOLON: return
            if self.at(K.RBRACE): return
            if top and self.current.kind in TYPE_NAMES: return
            self.take()
    def parse(self):
        funcs=[]
        while not self.at(K.EOF):
            start=self.i
            try: funcs.append(self.function())
            except ParseError as e:
                self.error(str(e)); self.synchronize(top=True)
                if self.i==start and not self.at(K.EOF): self.take()
        if self.errors: return ParseResult(None,tuple(self.errors))
        first=funcs[0].span if funcs else self.current.span
        last=funcs[-1].span if funcs else first
        return ParseResult(A.Program(self.join(first,last),tuple(funcs)),())
    def type_name(self, allow_void=True):
        t=self.current
        if t.kind not in TYPE_NAMES or (not allow_void and t.kind is K.VOID): raise ParseError("expected type")
        self.take(); return TYPE_NAMES[t.kind],t
    def function(self):
        typ,ts=self.type_name(); name=self.expect(K.IDENT,"expected function name"); self.expect(K.LPAREN)
        params=[]
        if not self.at(K.RPAREN):
            while True:
                pt,ptok=self.type_name(False); pn=self.expect(K.IDENT,"expected parameter name")
                params.append(A.Param(self.join(ptok.span,pn.span),pn.value,pt))
                if not self.match(K.COMMA): break
        self.expect(K.RPAREN); body=self.block()
        return A.FunctionDecl(self.join(ts.span,body.span),name.value,typ,tuple(params),body)
    def block(self):
        l=self.expect(K.LBRACE); statements=[]
        while not self.at(K.RBRACE,K.EOF):
            old=self.i
            try: statements.append(self.statement())
            except ParseError as e:
                self.error(str(e)); self.synchronize()
                if self.i==old and not self.at(K.EOF): self.take()
        r=self.expect(K.RBRACE,"expected '}'")
        return A.Block(self.join(l.span,r.span),tuple(statements))
    def statement(self):
        if self.at(K.LBRACE): return self.block()
        if self.at(K.SEMICOLON): t=self.take(); return A.EmptyStmt(t.span)
        if self.current.kind in (K.INT,K.BOOL,K.STRING):
            typ,t=self.type_name(False); name=self.expect(K.IDENT,"expected variable name")
            init=self.expression() if self.match(K.ASSIGN) else None; end=self.expect(K.SEMICOLON)
            return A.VarDecl(self.join(t.span,end.span),name.value,typ,init)
        if t:=self.match(K.IF):
            self.expect(K.LPAREN); cond=self.expression(); self.expect(K.RPAREN); yes=self.statement(); no=self.statement() if self.match(K.ELSE) else None
            return A.IfStmt(self.join(t.span,(no or yes).span),cond,yes,no)
        if t:=self.match(K.WHILE):
            self.expect(K.LPAREN); cond=self.expression(); self.expect(K.RPAREN); body=self.statement()
            return A.WhileStmt(self.join(t.span,body.span),cond,body)
        if t:=self.match(K.RETURN):
            value=None if self.at(K.SEMICOLON) else self.expression(); end=self.expect(K.SEMICOLON)
            return A.ReturnStmt(self.join(t.span,end.span),value)
        if self.at(K.IDENT) and self.tokens[min(self.i+1,len(self.tokens)-1)].kind is K.ASSIGN:
            name=self.take(); self.take(); value=self.expression(); end=self.expect(K.SEMICOLON)
            return A.ExprStmt(self.join(name.span,end.span),A.AssignExpr(self.join(name.span,value.span),name.value,value))
        expr=self.expression(); end=self.expect(K.SEMICOLON)
        return A.ExprStmt(self.join(expr.span,end.span),expr)
    def expression(self,min_bp=1):
        t=self.take()
        if t.kind is K.INT_LITERAL: left=A.IntLiteral(t.span,t.value)
        elif t.kind is K.STRING_LITERAL: left=A.StringLiteral(t.span,t.value)
        elif t.kind in (K.TRUE,K.FALSE): left=A.BoolLiteral(t.span,t.kind is K.TRUE)
        elif t.kind is K.IDENT:
            if self.match(K.LPAREN):
                args=[]
                if not self.at(K.RPAREN):
                    while True:
                        args.append(self.expression())
                        if not self.match(K.COMMA): break
                end=self.expect(K.RPAREN); left=A.CallExpr(self.join(t.span,end.span),t.value,tuple(args))
            else: left=A.NameExpr(t.span,t.value)
        elif t.kind is K.LPAREN:
            left=self.expression(); end=self.expect(K.RPAREN); left_span=self.join(t.span,end.span)
            # Parentheses do not add a node; keep exact source extent via wrapper-free expression clone.
            from dataclasses import replace
            left=replace(left,span=left_span,parenthesized=True) if isinstance(left,A.IntLiteral) else replace(left,span=left_span)
        elif t.kind in (K.BANG,K.MINUS,K.PLUS):
            op={K.BANG:"!",K.MINUS:"-",K.PLUS:"+"}[t.kind]; operand=self.expression(7); left=A.UnaryExpr(self.join(t.span,operand.span),op,operand)
        else: raise ParseError("expected expression")
        while self.current.kind in INFIX:
            bp,op=INFIX[self.current.kind]
            if bp<min_bp: break
            self.take(); right=self.expression(bp+1); left=A.BinaryExpr(self.join(left.span,right.span),op,left,right)
        return left


def parse(tokens: tuple[Token, ...]) -> ParseResult: return Parser(tokens).parse()
