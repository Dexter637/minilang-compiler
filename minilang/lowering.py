"""Lower typed syntax trees into per-function TAC and explicit CFGs."""
from dataclasses import dataclass
from . import ast_nodes as A
from .cfg import validate
from .sema import TypedFunction, TypedProgram
from .tac import BasicBlock, FunctionIR, Instruction, ModuleIR, Terminator
from .typesys import Type


@dataclass
class _Block:
    id: int
    instructions: list[Instruction]
    term: Terminator | None = None


class _FunctionLowerer:
    def __init__(self, typed: TypedFunction, program: TypedProgram):
        self.typed=typed; self.program=program; self.blocks=[]; self.register_types=[]
        self.current=self.new_block(); self.entry=self.current.id; self.exit=self.new_block().id
        self.function=typed.symbol
    def new_block(self):
        b=_Block(len(self.blocks),[]); self.blocks.append(b); return b
    def reg(self,typ):
        r=len(self.register_types); self.register_types.append(typ); return r
    def emit(self,op,dest=None,args=(),typ=None,span=None):
        self.current.instructions.append(Instruction(op,dest,tuple(args),typ,span))
    def terminate(self,op,*args,span=None):
        if self.current.term is None: self.current.term=Terminator(op,tuple(args),span)
    def jump(self,target): self.terminate("JUMP",target)
    def start(self,b): self.current=b
    def lower(self):
        self.stmt(self.typed.declaration.body)
        if self.current.term is None:
            if self.function.return_type is Type.VOID: self.terminate("RETURN",None,self.exit)
            else: self.terminate("JUMP",self.exit)
        if self.blocks[self.exit].term is None: self.blocks[self.exit].term=Terminator("UNREACHABLE")
        # Terminate any structurally created but unused blocks deterministically.
        for b in self.blocks:
            if b.term is None: b.term=Terminator("UNREACHABLE")
        pred={b.id:set() for b in self.blocks}; succ={b.id:set() for b in self.blocks}
        for b in self.blocks:
            t=b.term
            targets=(t.args[0],) if t.op=="JUMP" else (t.args[1],t.args[2]) if t.op=="BRANCH" else (t.args[1],) if t.op=="RETURN" and len(t.args)>1 else ()
            for target in targets: succ[b.id].add(target); pred[target].add(b.id)
        blocks=tuple(BasicBlock(b.id,tuple(b.instructions),b.term,tuple(sorted(pred[b.id])),tuple(sorted(succ[b.id]))) for b in self.blocks)
        fn=FunctionIR(self.function.function_index,self.function.name,self.function.return_type,self.function.param_types,
                      self.typed.slot_types,blocks,self.entry,self.exit,tuple(self.register_types))
        return fn
    def stmt(self,s):
        if self.current.term is not None: return
        if isinstance(s,A.Block):
            for x in s.statements: self.stmt(x)
        elif isinstance(s,A.VarDecl):
            if s.initializer is not None:
                v=self.expr(s.initializer); sym=self.program.resolved_symbols[id(s)]; self.emit("STORE_SLOT",args=(sym.slot,v),span=s.span)
        elif isinstance(s,A.ExprStmt):
            if isinstance(s.expr,A.AssignExpr): self.expr(s.expr)
            else: self.expr(s.expr)
        elif isinstance(s,A.ReturnStmt):
            v=self.expr(s.value) if s.value is not None else None; self.terminate("RETURN",v,self.exit,span=s.span)
        elif isinstance(s,A.IfStmt):
            cond=self.expr(s.condition); yes=self.new_block(); no=self.new_block() if s.else_branch else None; join=self.new_block()
            constant=s.condition.value if isinstance(s.condition,A.BoolLiteral) else None
            if constant is None: self.terminate("BRANCH",cond,yes.id,(no or join).id,span=s.condition.span)
            else: self.terminate("JUMP",yes.id if constant else (no or join).id,span=s.condition.span)
            self.start(yes); self.stmt(s.then_branch)
            if self.current.term is None: self.jump(join.id)
            if no:
                self.start(no); self.stmt(s.else_branch)
                if self.current.term is None: self.jump(join.id)
            self.start(join)
        elif isinstance(s,A.WhileStmt):
            cond_b=self.new_block(); body=self.new_block(); after=self.new_block(); self.jump(cond_b.id)
            self.start(cond_b); cond=self.expr(s.condition)
            if isinstance(s.condition,A.BoolLiteral): self.terminate("JUMP",body.id if s.condition.value else after.id,span=s.condition.span)
            else: self.terminate("BRANCH",cond,body.id,after.id,span=s.condition.span)
            self.start(body); self.stmt(s.body)
            if self.current.term is None: self.jump(cond_b.id)
            self.start(after)
    def expr(self,e):
        if e is None: return None
        typ=self.program.expression_types[id(e)]
        if isinstance(e,A.IntLiteral): r=self.reg(typ); self.emit("CONST",r,(e.value,),typ,e.span); return r
        if isinstance(e,A.BoolLiteral): r=self.reg(typ); self.emit("CONST",r,(e.value,),typ,e.span); return r
        if isinstance(e,A.StringLiteral): r=self.reg(typ); self.emit("CONST",r,(e.value,),typ,e.span); return r
        if isinstance(e,A.NameExpr):
            sym=self.program.resolved_symbols[id(e)]; r=self.reg(typ); self.emit("LOAD_SLOT",r,(sym.slot,),typ,e.span); return r
        if isinstance(e,A.AssignExpr):
            v=self.expr(e.value); sym=self.program.resolved_symbols[id(e)]; self.emit("STORE_SLOT",args=(sym.slot,v),span=e.span); return v
        if isinstance(e,A.UnaryExpr):
            if e.op=="-" and isinstance(e.operand,A.IntLiteral) and e.operand.value==1<<63:
                r=self.reg(Type.INT); self.emit("CONST",r,(-(1<<63),),Type.INT,e.span); return r
            v=self.expr(e.operand); r=self.reg(typ); self.emit("NEG" if e.op=="-" else "NOT" if e.op=="!" else "POS",r,(v,),typ,e.span); return r
        if isinstance(e,A.BinaryExpr) and e.op in ("&&","||"):
            result=self.reg(Type.BOOL); left=self.expr(e.left); rhs=self.new_block(); short=self.new_block(); join=self.new_block()
            if e.op=="&&": self.terminate("BRANCH",left,rhs.id,short.id,span=e.span); short_value=False
            else: self.terminate("BRANCH",left,short.id,rhs.id,span=e.span); short_value=True
            self.start(short); self.emit("CONST",result,(short_value,),Type.BOOL,e.span); self.jump(join.id)
            self.start(rhs); right=self.expr(e.right); self.emit("MOVE",result,(right,),Type.BOOL,e.span); self.jump(join.id)
            self.start(join); return result
        if isinstance(e,A.BinaryExpr):
            l=self.expr(e.left); rgt=self.expr(e.right); r=self.reg(typ)
            op={"+":"ADD","-":"SUB","*":"MUL","/":"DIV","%":"MOD","==":"EQ","!=":"NE","<":"LT","<=":"LE",">":"GT",">=":"GE"}[e.op]
            self.emit(op,r,(l,rgt),typ,e.span); return r
        if isinstance(e,A.CallExpr):
            args=tuple(self.expr(a) for a in e.args)
            if e.callee_name=="print": self.emit("PRINT",args=args,span=e.span); return None
            fs=self.program.resolved_symbols[id(e)]; dest=None if typ is Type.VOID else self.reg(typ)
            self.emit("CALL",dest,(fs.function_index,args),typ,e.span); return dest
        raise ValueError(f"unsupported expression {type(e).__name__}")


def lower(typed_program:TypedProgram)->ModuleIR:
    module=ModuleIR(tuple(_FunctionLowerer(fn,typed_program).lower() for fn in typed_program.functions),typed_program)
    validate(module)
    return module
