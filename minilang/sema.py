"""Name, type, slot, definite-assignment and return-path analysis."""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping
from . import ast_nodes as A
from .diagnostics import Diagnostic
from .symbols import FunctionSymbol, Symbol
from .typesys import Type
from .source import SourceMap


@dataclass(frozen=True, slots=True)
class TypedFunction:
    declaration: A.FunctionDecl
    symbol: FunctionSymbol
    symbols: tuple[Symbol, ...]
    slot_types: tuple[Type, ...]


@dataclass(frozen=True, slots=True)
class TypedProgram:
    functions: tuple[TypedFunction, ...]
    function_table: tuple[FunctionSymbol, ...]
    source_map: SourceMap
    expression_types: Mapping[int, Type]
    resolved_symbols: Mapping[int, Symbol | FunctionSymbol]


@dataclass(frozen=True, slots=True)
class SemanticResult:
    typed_program: TypedProgram | None
    diagnostics: tuple[Diagnostic, ...]


class Analyzer:
    def __init__(self, program: A.Program, source_map:SourceMap):
        self.program=program; self.source_map=source_map; self.errors=[]; self.functions={}; self.expression_types={}; self.resolved={}; self.next_symbol=0
    def err(self,code,msg,node): self.errors.append(Diagnostic("error",code,msg,node.span))
    def analyze(self):
        if len(self.program.functions)>65535:
            self.errors.append(Diagnostic("error","E_FUNCTION_LIMIT","program exceeds 65535 functions",self.program.span))
        for index,fn in enumerate(self.program.functions):
            try: ret=Type(fn.return_type); params=tuple(Type(p.type_name) for p in fn.params)
            except ValueError: continue
            if fn.name in self.functions: self.err("E_DUP_FUNCTION",f"duplicate function '{fn.name}'",fn); continue
            if len(params)>255: self.err("E_PARAM_LIMIT","function exceeds 255 parameters",fn)
            self.functions[fn.name]=FunctionSymbol(fn.name,params,ret,index,fn.span)
        main=self.functions.get("main")
        if main is None or main.param_types or main.return_type not in (Type.INT,Type.VOID):
            self.errors.append(Diagnostic("error","E_ENTRY_POINT","program requires exactly one int main() or void main()",self.program.span))
        results=[]
        for fn in self.program.functions:
            fs=self.functions.get(fn.name)
            if fs is None or fs.span != fn.span: continue
            results.append(self.function(fn,fs))
        typed=None if self.errors else TypedProgram(tuple(results),tuple(self.functions.values()),self.source_map,
            MappingProxyType(dict(self.expression_types)),MappingProxyType(dict(self.resolved)))
        return SemanticResult(typed,tuple(self.errors))
    def function(self,fn,fs):
        self.scopes=[{}]; self.symbols=[]; self.slot_types=[]; assigned=set()
        for p in fn.params:
            self.declare(p.name,Type(p.type_name),p,assigned,True)
        assigned,reachable=self.block(fn.body,assigned,True,False)
        if fs.return_type is not Type.VOID and reachable:
            self.err("E_MISSING_RETURN",f"non-void function '{fn.name}' may fall through",fn.body)
        return TypedFunction(fn,fs,tuple(self.symbols),tuple(self.slot_types))
    def declare(self,name,typ,node,assigned,initialized):
        scope=self.scopes[-1]
        if name in scope:
            self.err("E_DUP_VARIABLE",f"duplicate variable '{name}' in this scope",node); return None
        if len(self.slot_types)>=65535:
            self.err("E_SLOT_LIMIT","function exceeds 65535 local slots",node); return None
        sym=Symbol(self.next_symbol,name,typ,"parameter" if initialized else "local",len(self.slot_types),node.span); self.next_symbol+=1
        scope[name]=sym; self.symbols.append(sym); self.slot_types.append(typ); self.resolved[id(node)]=sym
        if initialized: assigned.add(sym.slot)
        return sym
    def lookup(self,name,node):
        for scope in reversed(self.scopes):
            if name in scope: return scope[name]
        self.err("E_UNRESOLVED_NAME",f"unresolved variable '{name}'",node); return None
    def block(self,b,assigned,reachable,new_scope=True):
        if new_scope: self.scopes.append({})
        state=set(assigned); live=reachable
        for stmt in b.statements:
            state,live=self.stmt(stmt,state,live)
        if new_scope:
            dead={s.slot for s in self.scopes[-1].values()}; self.scopes.pop(); state-=dead
        return state,live
    def stmt(self,s,assigned,reachable):
        if isinstance(s,A.Block): return self.block(s,assigned,reachable,True)
        if isinstance(s,A.VarDecl):
            try: typ=Type(s.type_name)
            except ValueError: typ=Type.INT
            sym=self.declare(s.name,typ,s,assigned,False)
            if s.initializer is not None:
                got=self.expr(s.initializer,assigned,reachable)
                if got is not typ: self.err("E_TYPE_MISMATCH",f"initializer for '{s.name}' must have type {typ.value}",s.initializer)
                if sym and reachable: assigned.add(sym.slot)
            return assigned,reachable
        if isinstance(s,A.ExprStmt): self.expr(s.expr,assigned,reachable); return assigned,reachable
        if isinstance(s,A.EmptyStmt): return assigned,reachable
        if isinstance(s,A.ReturnStmt):
            fs=self.current_function
            if s.value is None:
                if fs.return_type is not Type.VOID: self.err("E_RETURN_TYPE","return value required",s)
            else:
                got=self.expr(s.value,assigned,reachable)
                if fs.return_type is Type.VOID or got is not fs.return_type: self.err("E_RETURN_TYPE",f"return type must be {fs.return_type.value}",s.value)
            return assigned,False if reachable else reachable
        if isinstance(s,A.IfStmt):
            if self.expr(s.condition,assigned,reachable) is not Type.BOOL: self.err("E_CONDITION_TYPE","if condition must be bool",s.condition)
            before=set(assigned); condition=self.constant_bool(s.condition)
            ys,ylive=self.stmt(s.then_branch,set(before),reachable and condition is not False)
            if s.else_branch is None: nlive,ns=reachable and condition is not True,set(before)
            else: ns,nlive=self.stmt(s.else_branch,set(before),reachable and condition is not True)
            outs=[x for live,x in ((ylive,ys),(nlive,ns)) if live]
            return (set.intersection(*outs) if outs else before), bool(outs)
        if isinstance(s,A.WhileStmt):
            if self.expr(s.condition,assigned,reachable) is not Type.BOOL: self.err("E_CONDITION_TYPE","while condition must be bool",s.condition)
            condition=self.constant_bool(s.condition)
            self.stmt(s.body,set(assigned),reachable and condition is not False)
            if condition is True: return assigned,False
            if condition is False: return assigned,reachable
            return assigned,reachable
        return assigned,reachable
    def expr(self,e,assigned,reachable):
        t=Type.INT
        if isinstance(e,A.IntLiteral):
            if e.value>(1<<63)-1: self.err("E_INT_RANGE","2^63 is only valid as the direct operand of unary '-'",e)
        elif isinstance(e,A.BoolLiteral): t=Type.BOOL
        elif isinstance(e,A.StringLiteral): t=Type.STRING
        elif isinstance(e,A.NameExpr):
            sym=self.lookup(e.name,e)
            if sym:
                self.resolved[id(e)]=sym; t=sym.type
                if reachable and sym.slot not in assigned: self.err("E_UNINITIALIZED",f"'{e.name}' may be uninitialized",e)
        elif isinstance(e,A.AssignExpr):
            sym=self.lookup(e.name,e); got=self.expr(e.value,assigned,reachable)
            if sym:
                self.resolved[id(e)]=sym; t=sym.type
                if got is not t: self.err("E_TYPE_MISMATCH",f"assignment to '{e.name}' requires {t.value}",e)
                if reachable: assigned.add(sym.slot)
        elif isinstance(e,A.UnaryExpr):
            if e.op=="-" and isinstance(e.operand,A.IntLiteral) and not e.operand.parenthesized and e.operand.value==1<<63:
                t=Type.INT; self.expression_types[id(e.operand)]=Type.INT
            else:
                got=self.expr(e.operand,assigned,reachable)
                required=Type.BOOL if e.op=="!" else Type.INT
                if got is not required: self.err("E_OPERAND_TYPE",f"operator {e.op} requires {required.value}",e)
                t=required
        elif isinstance(e,A.BinaryExpr):
            a=self.expr(e.left,assigned,reachable)
            if e.op in ("&&","||"):
                before_right=set(assigned)
                left_const=self.constant_bool(e.left)
                right_reachable=reachable and not ((e.op=="&&" and left_const is False) or (e.op=="||" and left_const is True))
                b=self.expr(e.right,assigned,right_reachable)
                after_right=set(assigned)
                if left_const is None:
                    assigned.clear(); assigned.update(before_right & after_right)
                elif (e.op=="&&" and left_const is True) or (e.op=="||" and left_const is False):
                    assigned.update(after_right)
                else:
                    assigned.clear(); assigned.update(before_right)
            else:
                b=self.expr(e.right,assigned,reachable)
            if e.op in ("&&","||"):
                if a is not Type.BOOL or b is not Type.BOOL: self.err("E_OPERAND_TYPE",f"operator {e.op} requires bool operands",e)
                t=Type.BOOL
            elif e.op in ("+","-","*","/","%","<","<=",">",">="):
                if a is not Type.INT or b is not Type.INT: self.err("E_OPERAND_TYPE",f"operator {e.op} requires int operands",e)
                t=Type.BOOL if e.op in ("<","<=",">",">=") else Type.INT
            else:
                if a is Type.VOID or a is not b: self.err("E_OPERAND_TYPE","equality requires matching non-void types",e)
                t=Type.BOOL
        elif isinstance(e,A.CallExpr):
            args=[self.expr(x,assigned,reachable) for x in e.args]
            if e.callee_name=="print":
                if len(args)!=1 or (args and args[0] not in (Type.INT,Type.BOOL,Type.STRING)): self.err("E_CALL_TYPE","print expects one int, bool, or string",e)
                t=Type.VOID
            else:
                fs=self.functions.get(e.callee_name)
                if fs is None: self.err("E_UNRESOLVED_FUNCTION",f"unresolved function '{e.callee_name}'",e)
                else:
                    self.resolved[id(e)]=fs; t=fs.return_type
                    if len(args)!=len(fs.param_types): self.err("E_CALL_ARITY",f"'{e.callee_name}' expects {len(fs.param_types)} arguments",e)
                    elif tuple(args)!=fs.param_types: self.err("E_CALL_TYPE",f"argument types do not match '{e.callee_name}'",e)
        self.expression_types[id(e)]=t
        return t

    def constant_bool(self,e):
        value=self.constant_value(e)
        if value is not None and value[0] is Type.BOOL: return value[1]
        if isinstance(e,A.BoolLiteral): return e.value
        if isinstance(e,A.UnaryExpr) and e.op=="!":
            value=self.constant_bool(e.operand)
            return None if value is None else not value
        if isinstance(e,A.BinaryExpr) and e.op=="&&":
            left=self.constant_bool(e.left); right=self.constant_bool(e.right)
            if left is False or right is False: return False
            return True if left is True and right is True else None
        if isinstance(e,A.BinaryExpr) and e.op=="||":
            left=self.constant_bool(e.left); right=self.constant_bool(e.right)
            if left is True or right is True: return True
            return False if left is False and right is False else None
        return None

    def constant_value(self,e):
        """Evaluate side-effect-free constants without folding VM traps."""
        if isinstance(e,A.IntLiteral):
            return (Type.INT,e.value) if e.value <= (1<<63)-1 else None
        if isinstance(e,A.BoolLiteral): return Type.BOOL,e.value
        if isinstance(e,A.StringLiteral): return Type.STRING,e.value
        if isinstance(e,A.UnaryExpr):
            if e.op=="-" and isinstance(e.operand,A.IntLiteral) and not e.operand.parenthesized and e.operand.value==1<<63:
                return Type.INT,-(1<<63)
            value=self.constant_value(e.operand)
            if value is None: return None
            if e.op=="!" and value[0] is Type.BOOL: return Type.BOOL,not value[1]
            if e.op=="+" and value[0] is Type.INT: return value
            if e.op=="-" and value[0] is Type.INT: return Type.INT,self.wrap_i64(-value[1])
            return None
        if isinstance(e,A.BinaryExpr):
            left=self.constant_value(e.left)
            if e.op=="&&" and left==(Type.BOOL,False): return Type.BOOL,False
            if e.op=="||" and left==(Type.BOOL,True): return Type.BOOL,True
            right=self.constant_value(e.right)
            if left is None or right is None: return None
            a,b=left[1],right[1]; op=e.op
            if op=="&&": return Type.BOOL,bool(a and b)
            if op=="||": return Type.BOOL,bool(a or b)
            if op=="==": return Type.BOOL,a==b
            if op=="!=": return Type.BOOL,a!=b
            if op in ("<","<=",">",">="): return Type.BOOL,{"<":a<b,"<=":a<=b,">":a>b,">=":a>=b}[op]
            if op=="+": return Type.INT,self.wrap_i64(a+b)
            if op=="-": return Type.INT,self.wrap_i64(a-b)
            if op=="*": return Type.INT,self.wrap_i64(a*b)
            if op in ("/","%"):
                try:
                    if op=="/": return Type.INT,self.trunc_div(a,b)
                    if b==0: return None
                    if a==-(1<<63) and b==-1: return Type.INT,0
                    q=self.trunc_div(a,b)
                    return Type.INT,a-q*b
                except (ZeroDivisionError,OverflowError): return None
        return None

    @staticmethod
    def wrap_i64(value):
        value &= (1<<64)-1
        return value-(1<<64) if value>>63 else value

    @staticmethod
    def trunc_div(a,b):
        if b==0: raise ZeroDivisionError
        if a==-(1<<63) and b==-1: raise OverflowError
        q=abs(a)//abs(b)
        return -q if (a<0)!=(b<0) else q


def analyze(program:A.Program,*,source_map:SourceMap|None=None)->SemanticResult:
    analyzer=Analyzer(program,source_map or SourceMap("<memory>",""))
    # current function is explicit state used by return checking.
    original=analyzer.function
    def function_with_context(fn,fs):
        analyzer.current_function=fs
        return original(fn,fs)
    analyzer.function=function_with_context
    return analyzer.analyze()
